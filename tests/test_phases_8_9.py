#!/usr/bin/env python3
"""
Non-destructive integration & compliance test suite for Phases 8-9 (and Phase 7
P2 regression fixes) of the Airport Ground Handling PostgreSQL 16 coursework.

Covers SPEC Section 5 Acceptance Criteria 1-5:
  1. P2 regression fixes (stand Maintenance + Cancelled turnaround, EUR tariff vs USD invoice)
  2. 22 analytical queries in sql/07_queries.sql (headers, >=2 tables, >=7 subqueries,
     all 22 return > 0 rows, analytics_viewer executes all 17 non-HR queries)
  3. 9 secondary indexes in sql/08_indexes_optimization.sql (58 total in pg_indexes,
     idempotent re-execution under postgres)
  4. Benchmark outputs (data/benchmark_results.json & docs/optimization_report.md):
     Seq Scan -> Index*/Bitmap Index Scan, reduced buffers, speedup_x > 1.0 for Q04/Q08/Q11/Q16/Q03
  5. Snapshot docs/query_results_snapshot.md (Q01-Q22, 6 fn_*, 4 views, 5 sp_*) and
     clean DB invariant (flight_turnaround = 6000).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "airport_ground_handling"
DB_USER = "postgres"
DB_PASSWORD = "postgres_dev_password_change_me"

ALL_TABLES = {
    "airline",
    "aircraft_type",
    "terminal",
    "stand_type",
    "role",
    "employee",
    "equipment_type",
    "service_category",
    "delay_code",
    "handling_contract",
    "aircraft",
    "stand",
    "employee_role",
    "equipment",
    "service_type",
    "service_tariff",
    "flight_turnaround",
    "equipment_inspection",
    "service_order",
    "crew_assignment",
    "equipment_assignment",
    "delay_incident",
    "invoice",
    "invoice_line",
}

EXPECTED_SECONDARY_INDEXES = [
    "idx_service_order_active_turnaround",
    "idx_service_order_completed_cover",
    "idx_service_order_turnaround_id",
    "idx_flight_turnaround_sched_arr",
    "idx_flight_turnaround_aircraft_id",
    "idx_crew_assignment_started_at",
    "idx_equipment_assignment_from_equip",
    "idx_invoice_line_invoice_id_cover",
    "idx_delay_incident_reported_utc_code",
]

BENCHMARK_TARGETS = {
    "Q04": ("service_order", "idx_service_order_active_turnaround"),
    "Q08": ("crew_assignment", "idx_crew_assignment_started_at"),
    "Q11": ("equipment_assignment", "idx_equipment_assignment_from_equip"),
    "Q16": ("invoice_line", "idx_invoice_line_invoice_id_cover"),
    "Q03": ("flight_turnaround", "idx_flight_turnaround_sched_arr"),
}

ANALYTICS_VIEWER_ALLOWED_QUERIES = [
    "Q01", "Q02", "Q03", "Q04", "Q05", "Q06",
    "Q09", "Q10", "Q11",
    "Q13", "Q14", "Q15", "Q16", "Q17", "Q18", "Q19",
    "Q21",
]

HEADER_RE = re.compile(
    r"^--\s*(Q\d{2})\s*\|\s*Призначення:\s*(.+?)\s*\|\s*Бізнес-правила:\s*(.+?)\s*\|\s*Опис:\s*(.+?)\s*$"
)


def run_psql(
    sql: str | None = None,
    *,
    file_rel: str | None = None,
    tuples_only: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD
    cmd = [
        "psql",
        "-X",
        "-h",
        DB_HOST,
        "-p",
        DB_PORT,
        "-U",
        DB_USER,
        "-d",
        DB_NAME,
        "-v",
        "ON_ERROR_STOP=1",
    ]
    if tuples_only:
        cmd.extend(["-q", "-A", "-t", "-F", "|"])
    if file_rel is not None:
        cmd.extend(["-f", file_rel])
    return subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        env=env,
        input=sql,
        text=True,
        capture_output=True,
        check=False,
    )


def parse_queries_file() -> list[dict[str, str]]:
    text = (PROJECT_ROOT / "sql" / "07_queries.sql").read_text(encoding="utf-8")
    queries: list[dict[str, str]] = []
    current_meta: dict[str, str] | None = None
    sql_lines: list[str] = []

    for line in text.splitlines():
        m = HEADER_RE.match(line)
        if m:
            if current_meta is not None:
                current_meta["sql"] = "\n".join(sql_lines).strip().rstrip(";")
                queries.append(current_meta)
                sql_lines = []
            current_meta = {
                "code": m.group(1),
                "purpose": m.group(2),
                "rules": m.group(3),
                "description": m.group(4),
                "header": line,
            }
        elif current_meta is not None:
            sql_lines.append(line)

    if current_meta is not None:
        current_meta["sql"] = "\n".join(sql_lines).strip().rstrip(";")
        queries.append(current_meta)

    return queries


class Phase8And9Tests(unittest.TestCase):
    """Non-destructive acceptance tests for Phases 8-9 and Phase 7 P2 fixes."""

    def test_1_p2_regression_cancel_turnaround_on_maintenance_stand(self) -> None:
        sql = (
            "BEGIN;\n"
            "WITH target AS (\n"
            "  SELECT id, stand_id FROM flight_turnaround\n"
            "   WHERE stand_id IS NOT NULL AND status <> 'Cancelled' LIMIT 1\n"
            "), upd_stand AS (\n"
            "  UPDATE stand SET status = 'Maintenance' WHERE id = (SELECT stand_id FROM target)\n"
            ")\n"
            "UPDATE flight_turnaround SET status = 'Cancelled'\n"
            " WHERE id = (SELECT id FROM target)\n"
            "RETURNING status;\n"
            "ROLLBACK;"
        )
        res = run_psql(sql)
        self.assertEqual(res.returncode, 0, f"Cancelling turnaround on Maintenance stand failed:\n{res.stderr}")
        self.assertEqual(res.stdout.strip(), "Cancelled")

    def test_1_p2_regression_currency_mismatch_in_sp_generate_invoice(self) -> None:
        sql = (
            "BEGIN;\n"
            "DO $$\n"
            "DECLARE\n"
            "    v_aircraft_id   BIGINT;\n"
            "    v_airline_id    BIGINT;\n"
            "    v_wingspan      VARCHAR(1);\n"
            "    v_contract_id   BIGINT;\n"
            "    v_stype_id      BIGINT;\n"
            "    v_dispatcher_id BIGINT;\n"
            "    v_billing_id    BIGINT;\n"
            "    v_turn_id       BIGINT;\n"
            "    v_order_id      BIGINT;\n"
            "    v_invoice_id    BIGINT;\n"
            "BEGIN\n"
            "    SELECT a.id, a.airline_id, at.wingspan_category\n"
            "      INTO v_aircraft_id, v_airline_id, v_wingspan\n"
            "      FROM aircraft a JOIN aircraft_type at ON at.id = a.aircraft_type_id\n"
            "     LIMIT 1;\n"
            "    SELECT id INTO v_contract_id FROM handling_contract WHERE airline_id = v_airline_id AND status = 'Active' LIMIT 1;\n"
            "    SELECT er.employee_id INTO v_dispatcher_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'Dispatcher' LIMIT 1;\n"
            "    SELECT er.employee_id INTO v_billing_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1;\n"
            "\n"
            "    INSERT INTO service_type (service_category_id, code, name, measurement_unit, standard_duration_min)\n"
            "    VALUES ((SELECT id FROM service_category LIMIT 1), 'EUR_TEST', 'EUR Test Service', 'service', 15)\n"
            "    RETURNING id INTO v_stype_id;\n"
            "\n"
            "    INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, currency, valid_from, valid_to)\n"
            "    VALUES (v_stype_id, v_wingspan, 199.00, 'EUR', DATE '2026-01-01', NULL);\n"
            "\n"
            "    CALL sp_schedule_turnaround(v_aircraft_id, NULL, 'EUR101', 'EUR102', '2026-12-30 10:00+00', '2026-12-30 12:00+00', 'Scheduled', v_turn_id);\n"
            "    CALL sp_create_service_order_with_resources(v_turn_id, v_stype_id, v_dispatcher_id, '2026-12-30 10:15+00', '2026-12-30 10:30+00', 1.0, NULL, NULL, 'EUR check', v_order_id);\n"
            "    CALL sp_complete_service_order(v_order_id, '2026-12-30 10:15+00', '2026-12-30 10:30+00', 1.0, NULL, 'Done');\n"
            "    CALL sp_generate_invoice_for_contract(v_contract_id, DATE '2026-12-30', DATE '2026-12-30', v_billing_id, v_invoice_id);\n"
            "END $$;\n"
            "ROLLBACK;"
        )
        res = run_psql(sql)
        self.assertNotEqual(res.returncode, 0, "Expected EUR/USD currency mismatch to raise exception")
        self.assertIn("БП-16, БП-17", res.stderr)

    def test_2_queries_structure_subqueries_non_empty_and_roles(self) -> None:
        queries = parse_queries_file()
        self.assertEqual(
            [q["code"] for q in queries],
            [f"Q{i:02d}" for i in range(1, 23)],
            "Expected exactly 22 queries Q01..Q22 in sql/07_queries.sql",
        )

        # Verify >= 2 tables per query and >= 7 queries with subqueries
        subquery_count = 0
        for q in queries:
            sql_body = q["sql"]
            refs = set(
                re.findall(
                    r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)\b",
                    sql_body,
                    flags=re.IGNORECASE,
                )
            )
            schema_tables = refs & ALL_TABLES
            self.assertGreaterEqual(
                len(schema_tables),
                2,
                f"{q['code']} references fewer than 2 schema tables: {schema_tables}",
            )
            # Strip outer leading WITH/SELECT to detect nested SELECT subqueries
            nested_selects = len(re.findall(r"\(\s*SELECT\b", sql_body, flags=re.IGNORECASE))
            if nested_selects >= 1:
                subquery_count += 1

        self.assertGreaterEqual(
            subquery_count,
            7,
            f"Expected >= 7 queries containing subqueries, found {subquery_count}",
        )

        # Execute all 22 queries as postgres and assert row_count > 0
        for q in queries:
            res = run_psql(f"SELECT COUNT(*) FROM ({q['sql']}) AS _q_cnt;")
            self.assertEqual(res.returncode, 0, f"{q['code']} failed:\n{res.stderr}")
            cnt = int(res.stdout.strip())
            self.assertGreater(cnt, 0, f"{q['code']} returned 0 rows")

        # Execute all 17 non-HR queries as analytics_viewer
        for code in ANALYTICS_VIEWER_ALLOWED_QUERIES:
            q = next(item for item in queries if item["code"] == code)
            res = run_psql(
                f"BEGIN;\nSET LOCAL ROLE analytics_viewer;\n"
                f"SELECT COUNT(*) FROM ({q['sql']}) AS _av_cnt;\nROLLBACK;"
            )
            self.assertEqual(
                res.returncode,
                0,
                f"{code} failed under analytics_viewer:\n{res.stderr}",
            )
            self.assertGreater(int(res.stdout.strip()), 0, f"{code} returned 0 rows under analytics_viewer")

        # Confirm HR query Q07 is denied to analytics_viewer
        q07 = next(item for item in queries if item["code"] == "Q07")
        res_hr = run_psql(
            f"BEGIN;\nSET LOCAL ROLE analytics_viewer;\n"
            f"SELECT COUNT(*) FROM ({q07['sql']}) AS _hr_cnt;\nROLLBACK;"
        )
        self.assertNotEqual(res_hr.returncode, 0)
        self.assertIn("permission denied", res_hr.stderr.lower())

    def test_3_indexes_58_total_and_idempotency(self) -> None:
        # Idempotent re-run under postgres
        res_idemp = run_psql(file_rel="sql/08_indexes_optimization.sql", tuples_only=False)
        self.assertEqual(res_idemp.returncode, 0, f"08_indexes_optimization.sql failed:\n{res_idemp.stderr}")

        res_idx = run_psql(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' ORDER BY indexname;"
        )
        self.assertEqual(res_idx.returncode, 0, res_idx.stderr)
        indexes = [line.strip() for line in res_idx.stdout.splitlines() if line.strip()]
        self.assertEqual(len(indexes), 58, f"Expected 58 indexes in public, got {len(indexes)}")
        for idx_name in EXPECTED_SECONDARY_INDEXES:
            self.assertIn(idx_name, indexes, f"Missing secondary index {idx_name}")

    def test_4_benchmark_results_and_optimization_report(self) -> None:
        json_path = PROJECT_ROOT / "data" / "benchmark_results.json"
        md_path = PROJECT_ROOT / "docs" / "optimization_report.md"
        self.assertTrue(json_path.is_file() and json_path.stat().st_size > 500)
        self.assertTrue(md_path.is_file() and md_path.stat().st_size > 500)

        data = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(data.get("queries"), ["Q04", "Q08", "Q11", "Q16", "Q03"])
        self.assertEqual(len(data.get("secondary_indexes", [])), 9)

        results_by_code = {item["code"]: item for item in data["results"]}
        self.assertEqual(set(results_by_code.keys()), set(BENCHMARK_TARGETS.keys()))

        md_text = md_path.read_text(encoding="utf-8")
        for code, (target_table, target_idx) in BENCHMARK_TARGETS.items():
            entry = results_by_code[code]
            before = entry["before"]
            after = entry["after"]

            before_scans = " | ".join(before["scan_nodes"])
            after_scans = " | ".join(after["scan_nodes"])

            self.assertIn(
                f"Seq Scan ({target_table})",
                before_scans,
                f"{code} before plan missing Seq Scan on {target_table}: {before['scan_nodes']}",
            )
            self.assertTrue(
                any(
                    target_idx in node
                    and any(k in node for k in ("Index Scan", "Index Only Scan", "Bitmap Index Scan"))
                    for node in after["scan_nodes"]
                ),
                f"{code} after plan missing index scan with {target_idx}: {after['scan_nodes']}",
            )
            self.assertLess(
                after["median_shared_buffers_total"],
                before["median_shared_buffers_total"],
                f"{code} buffers did not decrease",
            )
            self.assertLess(
                after["median_execution_time_ms"],
                before["median_execution_time_ms"],
                f"{code} execution time did not decrease",
            )
            self.assertGreater(entry["speedup_x"], 1.0, f"{code} speedup_x <= 1.0")
            self.assertIn(f"### {code}:", md_text)

    def test_5_snapshot_doc_and_clean_db_state(self) -> None:
        snap_path = PROJECT_ROOT / "docs" / "query_results_snapshot.md"
        self.assertTrue(snap_path.is_file() and snap_path.stat().st_size > 1000)
        snap_text = snap_path.read_text(encoding="utf-8")

        for i in range(1, 23):
            self.assertRegex(snap_text, rf"(?m)^### Q{i:02d}:", f"Missing Q{i:02d} in snapshot")

        for obj in (
            "fn_get_active_tariff",
            "fn_find_available_stands",
            "fn_calculate_turnaround_cost",
            "fn_get_expiring_permits_and_inspections",
            "fn_airline_delay_stats",
            "fn_equipment_utilization_rate",
            "vw_active_turnaround_board",
            "vw_gse_compliance_status",
            "vw_airline_billing_summary",
            "mv_delay_analytics_summary",
            "sp_schedule_turnaround",
            "sp_create_service_order_with_resources",
            "sp_complete_service_order",
            "sp_register_delay_incident",
            "sp_generate_invoice_for_contract",
        ):
            self.assertIn(obj, snap_text, f"Missing '{obj}' in docs/query_results_snapshot.md")

        # Verify database remains untouched after capture_query_results.py
        res_state = run_psql(
            "SELECT "
            "(SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'), "
            "(SELECT COUNT(*) FROM flight_turnaround), "
            "(SELECT COUNT(*) FROM pg_indexes WHERE schemaname = 'public'), "
            "(SELECT COUNT(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND NOT t.tgisinternal), "
            "(SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            " WHERE n.nspname = 'public' AND p.prokind IN ('f','p') "
            " AND p.proname NOT LIKE 'fn_trg_%' "
            " AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')), "
            "(SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind IN ('v','m'));"
        )
        self.assertEqual(res_state.returncode, 0, res_state.stderr)
        self.assertEqual(res_state.stdout.strip(), "24|6000|58|10|11|4")

    def test_6_p0_regression_equipment_utilization_zero_assignments(self) -> None:
        res = run_psql(
            "SELECT equipment_id, inventory_number, assignments_count, "
            "total_assigned_hours, total_engine_hours, utilization_pct "
            "FROM fn_equipment_utilization_rate(TIMESTAMPTZ '2026-11-01 00:00+00', TIMESTAMPTZ '2026-11-15 00:00+00');"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        rows = [line.split("|") for line in res.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 60, f"Expected 60 equipment rows, got {len(rows)}")

        zero_rows = [r for r in rows if int(r[2]) == 0]
        self.assertEqual(
            len(zero_rows),
            6,
            f"Expected 6 idle/non-working units with assignments_count=0, got {len(zero_rows)}",
        )
        for eq_id, inv, cnt, assigned_h, engine_h, util_pct in zero_rows:
            self.assertEqual(
                (assigned_h, engine_h, util_pct),
                ("0.00", "0.00", "0.00"),
                f"Non-zero metrics for idle equipment {eq_id} ({inv}): "
                f"assigned={assigned_h}, engine={engine_h}, util={util_pct}",
            )

        snap_text = (PROJECT_ROOT / "docs" / "query_results_snapshot.md").read_text(encoding="utf-8")
        m = re.search(
            r"### `?fn_equipment_utilization_rate`?\s*(.*?)\n---",
            snap_text,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(m, "Missing fn_equipment_utilization_rate section in snapshot")
        section = m.group(1)
        for line in section.splitlines():
            if not line.startswith("|") or line.startswith("| equipment_id") or line.startswith("| ---"):
                continue
            cols = [c.strip() for c in line.strip("|").split("|")]
            self.assertGreaterEqual(len(cols), 7, f"Unexpected markdown row: {line}")
            if cols[3] == "0":
                self.assertEqual(cols[4], "0.00", f"Unexpected assigned hours in snapshot row: {line}")
                self.assertEqual(cols[5], "0.00", f"Unexpected engine hours in snapshot row: {line}")
                self.assertEqual(cols[6], "0.00", f"Unexpected 100.00/non-zero pct for count=0: {line}")
            self.assertNotEqual(
                (cols[3], cols[6]),
                ("0", "100.00"),
                f"Found P0 bug in snapshot: assignments_count=0 with utilization_pct=100.00: {line}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
