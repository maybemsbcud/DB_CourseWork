#!/usr/bin/env python3
"""
Integration & compliance test suite for Phases 6-7 of the Airport Ground
Handling PostgreSQL 16 database coursework project.

Covers SPEC Section 5 Acceptance Criteria:
  - 5.1 Phase 6: Seed data generator (< 10s, 24 CSVs + sample_import_data.csv),
    03_import_data.sql idempotency & row counts & consistency & sequence sync,
    physical diagram generation (db_schema.svg + db_schema.png), and
    alternate deployment order (01 -> 02 -> 04 -> 03 -> 05 -> 06).
  - 5.2 Phase 7: Idempotency of 04/05/06 scripts, all 9 triggers (positive &
    negative BP-3..BP-18), all 6 functions, all 5 procedures (full E2E flow),
    GRANT EXECUTE checks under SET LOCAL ROLE, and all 4 views + permissions.

Leaves the database in a clean 01 -> 02 -> 03 -> 04 -> 05 -> 06 state with
refreshed mv_delay_analytics_summary ready for Phase 8.
"""

from __future__ import annotations

import os
import subprocess
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "airport_ground_handling"
DB_USER = "postgres"
DB_PASSWORD = "postgres_dev_password_change_me"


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


def deploy_stack(order: list[str]) -> None:
    for rel_path in order:
        res = run_psql(file_rel=rel_path, tuples_only=False)
        if res.returncode != 0:
            raise RuntimeError(f"Failed executing {rel_path}:\n{res.stderr}")


def ensure_clean_full_stack() -> None:
    deploy_stack(
        [
            "sql/01_schema.sql",
            "sql/02_roles_and_grants.sql",
            "sql/03_import_data.sql",
            "sql/04_triggers.sql",
            "sql/05_functions_procedures.sql",
            "sql/06_views.sql",
        ]
    )
    res = run_psql("REFRESH MATERIALIZED VIEW mv_delay_analytics_summary;", tuples_only=False)
    if res.returncode != 0:
        raise RuntimeError(f"Failed refreshing materialized view:\n{res.stderr}")


class Phase6SeedImportAndDiagramTests(unittest.TestCase):
    """Acceptance Criteria 5.1: Seed generator, import, sequences, diagram, dual order."""

    @classmethod
    def tearDownClass(cls) -> None:
        ensure_clean_full_stack()

    def test_5_1_1_generate_seed_data_under_10s_and_files(self) -> None:
        start = time.monotonic()
        res = subprocess.run(
            ["python3", "scripts/generate_seed_data.py"],
            cwd=PROJECT_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        elapsed = time.monotonic() - start
        self.assertEqual(res.returncode, 0, f"generate_seed_data.py failed:\n{res.stderr}")
        self.assertLess(elapsed, 10.0, f"generate_seed_data.py took {elapsed:.2f}s (>= 10s)")

        gen_dir = PROJECT_ROOT / "data" / "generated"
        csv_files = sorted(gen_dir.glob("*.csv"))
        self.assertEqual(len(csv_files), 24, f"Expected 24 CSVs in {gen_dir}, got {len(csv_files)}")
        for csv_file in csv_files:
            self.assertGreater(csv_file.stat().st_size, 0, f"Empty CSV: {csv_file}")

        sample_path = PROJECT_ROOT / "data" / "sample_import_data.csv"
        self.assertTrue(sample_path.is_file(), "Missing data/sample_import_data.csv")
        lines = [line for line in sample_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 51, f"Expected 51 lines (header + 50 rows), got {len(lines)}")

    def test_5_1_2_to_4_import_idempotency_volumes_consistency_and_sequences(self) -> None:
        deploy_stack(["sql/01_schema.sql", "sql/02_roles_and_grants.sql"])

        # Double run of 03_import_data.sql (idempotency + < 15s each)
        for run_idx in (1, 2):
            start = time.monotonic()
            res = run_psql(file_rel="sql/03_import_data.sql", tuples_only=False)
            elapsed = time.monotonic() - start
            self.assertEqual(res.returncode, 0, f"03_import_data.sql run #{run_idx} failed:\n{res.stderr}")
            self.assertLess(elapsed, 15.0, f"03_import_data.sql run #{run_idx} took {elapsed:.2f}s (>= 15s)")

        # Exact & minimum row counts per SPEC 5.1.3
        res_cnt = run_psql(
            "SELECT 'airline', COUNT(*) FROM airline UNION ALL "
            "SELECT 'aircraft_type', COUNT(*) FROM aircraft_type UNION ALL "
            "SELECT 'terminal', COUNT(*) FROM terminal UNION ALL "
            "SELECT 'stand_type', COUNT(*) FROM stand_type UNION ALL "
            "SELECT 'role', COUNT(*) FROM role UNION ALL "
            "SELECT 'employee', COUNT(*) FROM employee UNION ALL "
            "SELECT 'equipment_type', COUNT(*) FROM equipment_type UNION ALL "
            "SELECT 'service_category', COUNT(*) FROM service_category UNION ALL "
            "SELECT 'delay_code', COUNT(*) FROM delay_code UNION ALL "
            "SELECT 'handling_contract', COUNT(*) FROM handling_contract UNION ALL "
            "SELECT 'aircraft', COUNT(*) FROM aircraft UNION ALL "
            "SELECT 'stand', COUNT(*) FROM stand UNION ALL "
            "SELECT 'employee_role', COUNT(*) FROM employee_role UNION ALL "
            "SELECT 'equipment', COUNT(*) FROM equipment UNION ALL "
            "SELECT 'service_type', COUNT(*) FROM service_type UNION ALL "
            "SELECT 'service_tariff', COUNT(*) FROM service_tariff UNION ALL "
            "SELECT 'flight_turnaround', COUNT(*) FROM flight_turnaround UNION ALL "
            "SELECT 'equipment_inspection', COUNT(*) FROM equipment_inspection UNION ALL "
            "SELECT 'service_order', COUNT(*) FROM service_order UNION ALL "
            "SELECT 'crew_assignment', COUNT(*) FROM crew_assignment UNION ALL "
            "SELECT 'equipment_assignment', COUNT(*) FROM equipment_assignment UNION ALL "
            "SELECT 'delay_incident', COUNT(*) FROM delay_incident UNION ALL "
            "SELECT 'invoice', COUNT(*) FROM invoice UNION ALL "
            "SELECT 'invoice_line', COUNT(*) FROM invoice_line;"
        )
        self.assertEqual(res_cnt.returncode, 0, res_cnt.stderr)
        counts = {
            row.split("|")[0]: int(row.split("|")[1])
            for row in res_cnt.stdout.splitlines()
            if row.strip()
        }
        exact_expected = {
            "airline": 12,
            "aircraft_type": 10,
            "terminal": 3,
            "stand_type": 4,
            "role": 6,
            "employee": 80,
            "equipment_type": 8,
            "service_category": 6,
            "delay_code": 24,
            "handling_contract": 24,
            "aircraft": 50,
            "stand": 30,
            "equipment": 60,
            "service_type": 20,
            "service_tariff": 360,
            "flight_turnaround": 6000,
        }
        for tbl, exp in exact_expected.items():
            self.assertEqual(counts[tbl], exp, f"Row count mismatch for {tbl}: {counts[tbl]} != {exp}")

        self.assertGreaterEqual(counts["service_order"], 28000)
        self.assertGreaterEqual(counts["invoice"], 250)
        self.assertGreaterEqual(counts["invoice_line"], 18000)
        self.assertGreater(counts["employee_role"], 0)
        self.assertGreater(counts["equipment_inspection"], 0)
        self.assertGreater(counts["crew_assignment"], 0)
        self.assertGreater(counts["equipment_assignment"], 0)
        self.assertGreater(counts["delay_incident"], 0)

        # Consistency checks: 0 Cancelled assignments & 0 invoice.total_amount discrepancies
        res_cons = run_psql(
            "SELECT "
            "(SELECT COUNT(*) FROM crew_assignment ca JOIN service_order so ON so.id = ca.service_order_id WHERE so.status = 'Cancelled'), "
            "(SELECT COUNT(*) FROM equipment_assignment ea JOIN service_order so ON so.id = ea.service_order_id WHERE so.status = 'Cancelled'), "
            "(SELECT COUNT(*) FROM invoice i LEFT JOIN ("
            "  SELECT invoice_id, COALESCE(SUM(line_amount), 0)::NUMERIC(14,2) AS calc_sum "
            "  FROM invoice_line GROUP BY invoice_id"
            ") s ON s.invoice_id = i.id "
            "WHERE i.total_amount <> COALESCE(s.calc_sum, 0.00));"
        )
        self.assertEqual(res_cons.returncode, 0, res_cons.stderr)
        self.assertEqual(res_cons.stdout.strip(), "0|0|0")

        # All 25 sequences synchronized (check last_value >= MAX(id) + test INSERT without id/numbers in rolled-back tx)
        res_seq_check = run_psql(
            "DO $$\n"
            "DECLARE\n"
            "    v_tbl TEXT;\n"
            "    v_seq TEXT;\n"
            "    v_max BIGINT;\n"
            "    v_last BIGINT;\n"
            "BEGIN\n"
            "    FOR v_tbl IN\n"
            "        SELECT table_name FROM information_schema.tables\n"
            "         WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name <> 'employee_role'\n"
            "    LOOP\n"
            "        v_seq := pg_get_serial_sequence(v_tbl, 'id');\n"
            "        EXECUTE format('SELECT COALESCE(MAX(id), 0) FROM %I', v_tbl) INTO v_max;\n"
            "        EXECUTE format('SELECT last_value FROM %s', v_seq) INTO v_last;\n"
            "        IF v_last < GREATEST(v_max, 1) THEN\n"
            "            RAISE EXCEPTION 'Sequence % out of sync: last_value=%, max(id)=%', v_seq, v_last, v_max;\n"
            "        END IF;\n"
            "    END LOOP;\n"
            "END $$;"
        )
        self.assertEqual(res_seq_check.returncode, 0, res_seq_check.stderr)

        res_seq_ins = run_psql(
            "BEGIN;\n"
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('ZZ', 'ZZZ', 'Test Airline', 'UA');\n"
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status)\n"
            "  VALUES ((SELECT id FROM airline WHERE iata_code = 'ZZ'), '2026-01-01', '2026-12-31', 'Active')\n"
            "  RETURNING contract_number;\n"
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, status)\n"
            "  VALUES ((SELECT id FROM handling_contract ORDER BY id DESC LIMIT 1),\n"
            "          (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1),\n"
            "          '2026-06-01', '2026-07-01', 'Draft')\n"
            "  RETURNING invoice_number;\n"
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end)\n"
            "  VALUES ((SELECT id FROM flight_turnaround WHERE status <> 'Cancelled' LIMIT 1),\n"
            "          (SELECT id FROM service_type LIMIT 1),\n"
            "          (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'Dispatcher' LIMIT 1),\n"
            "          '2026-12-20 10:00+00', '2026-12-20 10:30+00')\n"
            "  RETURNING id;\n"
            "ROLLBACK;"
        )
        self.assertEqual(res_seq_ins.returncode, 0, f"Sequence INSERT test failed:\n{res_seq_ins.stderr}")
        out_lines = [l.strip() for l in res_seq_ins.stdout.splitlines() if l.strip()]
        self.assertTrue(any(l.startswith("SGHA-") for l in out_lines), out_lines)
        self.assertTrue(any(l.startswith("INV-") for l in out_lines), out_lines)

    def test_5_1_5_physical_schema_diagram_generation(self) -> None:
        res = subprocess.run(
            ["python3", "scripts/generate_db_schema_diagram.py"],
            cwd=PROJECT_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, f"generate_db_schema_diagram.py failed:\n{res.stderr}")

        svg_path = PROJECT_ROOT / "diagrams" / "db_schema.svg"
        png_path = PROJECT_ROOT / "diagrams" / "db_schema.png"
        self.assertTrue(svg_path.is_file() and svg_path.stat().st_size > 1000, "db_schema.svg missing or too small")
        self.assertTrue(png_path.is_file() and png_path.stat().st_size > 1000, "db_schema.png missing or too small")
        self.assertIn("<svg", svg_path.read_text(encoding="utf-8")[:500])
        self.assertEqual(png_path.read_bytes()[:4], b"\x89PNG")

    def test_5_1_6_alternate_order_triggers_before_import(self) -> None:
        deploy_stack(
            [
                "sql/01_schema.sql",
                "sql/02_roles_and_grants.sql",
                "sql/04_triggers.sql",
                "sql/03_import_data.sql",
                "sql/05_functions_procedures.sql",
                "sql/06_views.sql",
            ]
        )
        res = run_psql("SELECT COUNT(*) FROM flight_turnaround;")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(int(res.stdout.strip()), 6000)


class Phase7TriggersFunctionsProceduresViewsTests(unittest.TestCase):
    """Acceptance Criteria 5.2: Triggers, functions, procedures, views, EXECUTE/SELECT grants."""

    @classmethod
    def setUpClass(cls) -> None:
        ensure_clean_full_stack()

    @classmethod
    def tearDownClass(cls) -> None:
        ensure_clean_full_stack()

    def assert_tx_ok(self, sql: str) -> str:
        res = run_psql(f"BEGIN;\n{sql}\nROLLBACK;")
        self.assertEqual(
            res.returncode,
            0,
            f"Expected SQL transaction to succeed, got error:\n{res.stderr}\nSQL:\n{sql}",
        )
        return res.stdout.strip()

    def assert_tx_fails(self, sql: str, expected_substr: str) -> None:
        res = run_psql(f"BEGIN;\n{sql}\nROLLBACK;")
        self.assertNotEqual(
            res.returncode,
            0,
            f"Expected SQL to FAIL with '{expected_substr}', but succeeded!\nSQL:\n{sql}",
        )
        self.assertIn(
            expected_substr.lower(),
            res.stderr.lower(),
            f"Expected '{expected_substr}' in stderr, got:\n{res.stderr}",
        )

    def test_5_2_1_idempotency_of_04_05_06_scripts(self) -> None:
        for script in ("sql/04_triggers.sql", "sql/05_functions_procedures.sql", "sql/06_views.sql"):
            for run_idx in (1, 2):
                res = run_psql(file_rel=script, tuples_only=False)
                self.assertEqual(res.returncode, 0, f"{script} run #{run_idx} failed:\n{res.stderr}")

        # Verify exact counts of triggers, functions, procedures, views
        res_meta = run_psql(
            "SELECT "
            "(SELECT COUNT(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
            " JOIN pg_namespace n ON n.oid = c.relnamespace "
            " WHERE n.nspname = 'public' AND NOT t.tgisinternal), "
            "(SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            " WHERE n.nspname = 'public' AND p.proname LIKE 'fn_%' AND p.proname NOT LIKE 'fn_trg_%'), "
            "(SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            " WHERE n.nspname = 'public' AND p.proname LIKE 'sp_%'), "
            "(SELECT COUNT(*) FROM pg_views WHERE schemaname = 'public'), "
            "(SELECT COUNT(*) FROM pg_matviews WHERE schemaname = 'public');"
        )
        self.assertEqual(res_meta.returncode, 0, res_meta.stderr)
        self.assertEqual(res_meta.stdout.strip(), "10|6|5|3|1")

        # Verify trg_verify_invoice_totals_stmt is statement-level ((tgtype & 1) = 0)
        res_stmt = run_psql(
            "SELECT (t.tgtype & 1) = 0 "
            "FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' "
            "  AND c.relname = 'invoice_line' "
            "  AND t.tgname = 'trg_verify_invoice_totals_stmt' "
            "  AND NOT t.tgisinternal;"
        )
        self.assertEqual(res_stmt.returncode, 0, res_stmt.stderr)
        self.assertEqual(res_stmt.stdout.strip(), "t")

    def test_5_2_2_trigger_1_stand_compatibility_and_min_turnaround(self) -> None:
        # Category E aircraft on category C stand -> ERROR [БП-3]
        self.assert_tx_fails(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES ("
            "  (SELECT a.id FROM aircraft a JOIN aircraft_type at ON at.id = a.aircraft_type_id WHERE at.wingspan_category = 'E' LIMIT 1),"
            "  (SELECT id FROM stand WHERE max_wingspan_category = 'C' AND status = 'Available' LIMIT 1),"
            "  'LH901', 'LH902', '2026-12-29 10:00+00', '2026-12-29 13:00+00'"
            ");",
            "БП-3",
        )
        # Stand in Maintenance -> ERROR [БП-3]
        self.assert_tx_fails(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES ("
            "  (SELECT a.id FROM aircraft a JOIN aircraft_type at ON at.id = a.aircraft_type_id WHERE at.wingspan_category = 'C' LIMIT 1),"
            "  (SELECT id FROM stand WHERE status = 'Maintenance' LIMIT 1),"
            "  'PS901', 'PS902', '2026-12-29 10:00+00', '2026-12-29 12:00+00'"
            ");",
            "БП-3",
        )
        # Duration < min_turnaround_min (e.g. 5 min) -> ERROR [БП-5]
        self.assert_tx_fails(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES ("
            "  (SELECT a.id FROM aircraft a JOIN aircraft_type at ON at.id = a.aircraft_type_id WHERE at.wingspan_category = 'C' LIMIT 1),"
            "  (SELECT id FROM stand WHERE max_wingspan_category = 'C' AND status = 'Available' LIMIT 1),"
            "  'PS903', 'PS904', '2026-12-29 10:00+00', '2026-12-29 10:05+00'"
            ");",
            "БП-5",
        )
        # Compatible Available stand + sufficient turnaround duration -> OK
        self.assert_tx_ok(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES ("
            "  (SELECT a.id FROM aircraft a JOIN aircraft_type at ON at.id = a.aircraft_type_id WHERE at.wingspan_category = 'C' LIMIT 1),"
            "  (SELECT id FROM stand WHERE max_wingspan_category = 'F' AND status = 'Available' LIMIT 1),"
            "  'PS905', 'PS906', '2026-12-29 10:00+00', '2026-12-29 12:00+00'"
            ");"
        )

    def test_5_2_2_triggers_2_3_4_author_roles_and_invoice_contract(self) -> None:
        # Trigger 2: dispatcher without 'Dispatcher' role -> ERROR [БП-7]
        self.assert_tx_fails(
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end) "
            "VALUES ("
            "  (SELECT id FROM flight_turnaround WHERE status <> 'Cancelled' LIMIT 1),"
            "  (SELECT id FROM service_type LIMIT 1),"
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id "
            "    WHERE r.name = 'BillingManager' AND NOT EXISTS ("
            "      SELECT 1 FROM employee_role er2 JOIN role r2 ON r2.id = er2.role_id "
            "      WHERE er2.employee_id = er.employee_id AND r2.name = 'Dispatcher') LIMIT 1),"
            "  '2026-12-29 10:00+00', '2026-12-29 10:30+00'"
            ");",
            "БП-7",
        )
        # Trigger 2: non-Cancelled order on Cancelled turnaround -> ERROR [БП-6]
        self.assert_tx_fails(
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end, status) "
            "VALUES ("
            "  (SELECT id FROM flight_turnaround WHERE status = 'Cancelled' LIMIT 1),"
            "  (SELECT id FROM service_type LIMIT 1),"
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'Dispatcher' LIMIT 1),"
            "  '2026-12-29 10:00+00', '2026-12-29 10:30+00', 'Planned'"
            ");",
            "БП-6",
        )
        # Trigger 3: inspector without 'GSEInspector' role -> ERROR [БП-7]
        self.assert_tx_fails(
            "INSERT INTO equipment_inspection (equipment_id, inspector_id, inspection_date, valid_until, result) "
            "VALUES ("
            "  (SELECT id FROM equipment LIMIT 1),"
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id "
            "    WHERE r.name = 'BillingManager' AND NOT EXISTS ("
            "      SELECT 1 FROM employee_role er2 JOIN role r2 ON r2.id = er2.role_id "
            "      WHERE er2.employee_id = er.employee_id AND r2.name = 'GSEInspector') LIMIT 1),"
            "  '2026-06-01', '2027-06-01', 'Passed'"
            ");",
            "БП-7",
        )
        # Trigger 4: invoice author without 'BillingManager' role -> ERROR [БП-7]
        self.assert_tx_fails(
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, status) "
            "VALUES ("
            "  (SELECT id FROM handling_contract WHERE status = 'Active' LIMIT 1),"
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id "
            "    WHERE r.name = 'Dispatcher' AND NOT EXISTS ("
            "      SELECT 1 FROM employee_role er2 JOIN role r2 ON r2.id = er2.role_id "
            "      WHERE er2.employee_id = er.employee_id AND r2.name = 'BillingManager') LIMIT 1),"
            "  '2026-06-01', '2026-07-01', 'Issued'"
            ");",
            "БП-7",
        )
        # Trigger 4: Issued invoice on Expired contract -> ERROR [БП-16]
        self.assert_tx_fails(
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, status) "
            "VALUES ("
            "  (SELECT id FROM handling_contract WHERE status = 'Expired' LIMIT 1),"
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1),"
            "  '2025-06-01', '2025-07-01', 'Issued'"
            ");",
            "БП-16",
        )
        # Trigger 4: issue_date outside contract dates -> ERROR [БП-16]
        self.assert_tx_fails(
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, status) "
            "VALUES ("
            "  (SELECT id FROM handling_contract WHERE status = 'Active' LIMIT 1),"
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1),"
            "  '2030-01-01', '2030-02-01', 'Draft'"
            ");",
            "БП-16",
        )

    def test_5_2_2_triggers_5_6_employee_permit_and_equipment_readiness(self) -> None:
        create_order_sql = (
            "INSERT INTO service_order (id, turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end, status) "
            "VALUES (999001, (SELECT id FROM flight_turnaround WHERE status <> 'Cancelled' LIMIT 1), "
            "(SELECT id FROM service_type LIMIT 1), "
            "(SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'Dispatcher' LIMIT 1), "
            "'2026-12-28 10:00+00', '2026-12-28 10:30+00', 'Planned');\n"
        )
        # Trigger 5: employee status <> 'Active' -> ERROR [БП-8]
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (999001, (SELECT id FROM employee WHERE status <> 'Active' LIMIT 1), 'Operator', "
            "'2026-12-28 10:00+00', '2026-12-28 10:30+00');",
            "БП-8",
        )
        # Trigger 5: employee without operational role (e.g. BillingManager) -> ERROR [БП-8]
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (999001, "
            "(SELECT e.id FROM employee e JOIN employee_role er ON er.employee_id = e.id JOIN role r ON r.id = er.role_id "
            " WHERE e.status = 'Active' AND r.name = 'BillingManager' LIMIT 1), "
            "'Operator', '2026-12-28 10:00+00', '2026-12-28 10:30+00');",
            "БП-8",
        )
        # Trigger 5: expired permit_valid_until -> ERROR [БП-8]
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO employee (id, personnel_number, full_name, position, ramp_permit_number, permit_category, permit_valid_until, status) "
            "VALUES (999010, 'EXP-999', 'Expired Emp', 'Operator', 'RP-EXP-999', 'L4_FUEL_DEICE', '2026-12-01', 'Active');\n"
            "INSERT INTO employee_role (employee_id, role_id) VALUES (999010, (SELECT id FROM role WHERE name = 'RampAgent'));\n"
            "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (999001, 999010, 'Operator', '2026-12-28 10:00+00', '2026-12-28 10:30+00');",
            "БП-8",
        )
        # Trigger 5 & 6 symmetry: L1_RAMP crew vs L4_FUEL_DEICE equipment in BOTH orders -> ERROR [БП-8]
        # Order A: equipment first, then crew
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to) "
            "VALUES (999001, "
            "(SELECT eq.id FROM equipment eq JOIN equipment_type et ON et.id = eq.equipment_type_id "
            " WHERE eq.status = 'Serviceable' AND et.required_permit_category = 'L4_FUEL_DEICE' LIMIT 1), "
            "'2026-12-28 10:00+00', '2026-12-28 10:30+00');\n"
            "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (999001, "
            "(SELECT e.id FROM employee e JOIN employee_role er ON er.employee_id = e.id JOIN role r ON r.id = er.role_id "
            " WHERE e.status = 'Active' AND e.permit_category = 'L1_RAMP' AND r.name IN ('RampAgent','EquipmentOperator') LIMIT 1), "
            "'Operator', '2026-12-28 10:00+00', '2026-12-28 10:30+00');",
            "БП-8",
        )
        # Order B: crew first, then equipment
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (999001, "
            "(SELECT e.id FROM employee e JOIN employee_role er ON er.employee_id = e.id JOIN role r ON r.id = er.role_id "
            " WHERE e.status = 'Active' AND e.permit_category = 'L1_RAMP' AND r.name IN ('RampAgent','EquipmentOperator') LIMIT 1), "
            "'Operator', '2026-12-28 10:00+00', '2026-12-28 10:30+00');\n"
            "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to) "
            "VALUES (999001, "
            "(SELECT eq.id FROM equipment eq JOIN equipment_type et ON et.id = eq.equipment_type_id "
            " WHERE eq.status = 'Serviceable' AND et.required_permit_category = 'L4_FUEL_DEICE' LIMIT 1), "
            "'2026-12-28 10:00+00', '2026-12-28 10:30+00');",
            "БП-8",
        )
        # Trigger 6: equipment UnderRepair -> ERROR [БП-10]
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to) "
            "VALUES (999001, (SELECT id FROM equipment WHERE status = 'UnderRepair' LIMIT 1), "
            "'2026-12-28 10:00+00', '2026-12-28 10:30+00');",
            "БП-10",
        )
        # Trigger 6: Serviceable equipment without valid Passed inspection in 2030 -> ERROR [БП-10]
        self.assert_tx_fails(
            create_order_sql
            + "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to) "
            "VALUES (999001, (SELECT id FROM equipment WHERE status = 'Serviceable' LIMIT 1), "
            "'2030-05-01 10:00+00', '2030-05-01 10:30+00');",
            "БП-10",
        )

    def test_5_2_2_triggers_7_8_9_delay_invoice_line_and_recalc(self) -> None:
        # Trigger 7: service_order_id from a DIFFERENT turnaround -> ERROR [БП-15]
        self.assert_tx_fails(
            "WITH pair AS ("
            "  SELECT ft.id AS t1, (SELECT so.id FROM service_order so WHERE so.turnaround_id <> ft.id LIMIT 1) AS o2 "
            "  FROM flight_turnaround ft LIMIT 1"
            ") "
            "INSERT INTO delay_incident (turnaround_id, service_order_id, delay_code_id, reported_by_id, delay_minutes, responsible_party) "
            "SELECT t1, o2, (SELECT id FROM delay_code LIMIT 1), "
            "(SELECT id FROM employee WHERE status = 'Active' LIMIT 1), 15, 'GroundHandler' FROM pair;",
            "БП-15",
        )
        # Trigger 8: non-Completed service_order -> ERROR [БП-17]
        self.assert_tx_fails(
            "WITH ord AS ("
            "  SELECT so.id AS order_id, so.service_type_id, a.airline_id, at.wingspan_category "
            "  FROM service_order so "
            "  JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "  JOIN aircraft a ON a.id = ft.aircraft_id "
            "  JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "  WHERE so.status = 'Planned' LIMIT 1"
            "), inv AS ("
            "  INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, status) "
            "  SELECT (SELECT hc.id FROM handling_contract hc, ord WHERE hc.airline_id = ord.airline_id AND hc.status = 'Active' LIMIT 1), "
            "         (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1), "
            "         '2026-12-10', '2027-01-10', 'Draft' RETURNING id"
            ") "
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, "
            "  (SELECT st.id FROM service_tariff st WHERE st.service_type_id = ord.service_type_id AND st.wingspan_category = ord.wingspan_category LIMIT 1), "
            "  1, 100.00 FROM inv, ord;",
            "БП-17",
        )
        # Trigger 8: service_order of a DIFFERENT airline -> ERROR [БП-18]
        self.assert_tx_fails(
            "WITH ord AS ("
            "  SELECT so.id AS order_id, so.service_type_id, a.airline_id, at.wingspan_category "
            "  FROM service_order so "
            "  JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "  JOIN aircraft a ON a.id = ft.aircraft_id "
            "  JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "  WHERE so.status = 'Completed' "
            "    AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "  LIMIT 1"
            "), inv AS ("
            "  INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, status) "
            "  SELECT (SELECT hc.id FROM handling_contract hc, ord WHERE hc.airline_id <> ord.airline_id AND hc.status = 'Active' LIMIT 1), "
            "         (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1), "
            "         '2026-12-10', '2027-01-10', 'Draft' RETURNING id"
            ") "
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, "
            "  (SELECT st.id FROM service_tariff st WHERE st.service_type_id = ord.service_type_id AND st.wingspan_category = ord.wingspan_category LIMIT 1), "
            "  1, 100.00 FROM inv, ord;",
            "БП-18",
        )
        # Trigger 8/9: БП-19 negative checks (tariff mismatched by service_type, wingspan, currency, or date)
        base_inv_with_order = (
            "WITH ord AS ("
            "  SELECT so.id AS order_id, so.service_type_id, so.quantity, a.airline_id, at.wingspan_category,"
            "         COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) AS service_date"
            "  FROM service_order so "
            "  JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "  JOIN aircraft a ON a.id = ft.aircraft_id "
            "  JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "  WHERE so.status = 'Completed' "
            "    AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) >= DATE '2026-01-01' "
            "    AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "  LIMIT 1"
            "), inv AS ("
            "  INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, currency, status) "
            "  SELECT (SELECT hc.id FROM handling_contract hc, ord WHERE hc.airline_id = ord.airline_id AND hc.status = 'Active' LIMIT 1), "
            "         (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1), "
            "         '2026-12-10', '2027-01-10', 'USD', 'Draft' RETURNING id"
            ") "
        )
        # BP-19 #1: mismatched service_type_id
        self.assert_tx_fails(
            base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, "
            "  (SELECT st.id FROM service_tariff st "
            "    WHERE st.service_type_id <> ord.service_type_id "
            "      AND st.wingspan_category = ord.wingspan_category "
            "      AND st.currency = 'USD' "
            "      AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') LIMIT 1), "
            "  1, 100.00 FROM inv, ord;",
            "вид послуги тарифу",
        )
        # BP-19 #2: mismatched wingspan_category
        self.assert_tx_fails(
            base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, "
            "  (SELECT st.id FROM service_tariff st "
            "    WHERE st.service_type_id = ord.service_type_id "
            "      AND st.wingspan_category <> ord.wingspan_category "
            "      AND st.currency = 'USD' "
            "      AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') LIMIT 1), "
            "  1, 100.00 FROM inv, ord;",
            "категорія розмаху крила тарифу",
        )
        # BP-19 #3: mismatched currency (EUR tariff vs USD invoice)
        self.assert_tx_fails(
            "WITH ord AS ("
            "  SELECT so.id AS order_id, so.service_type_id, a.airline_id, at.wingspan_category, "
            "         COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) AS service_date "
            "  FROM service_order so "
            "  JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "  JOIN aircraft a ON a.id = ft.aircraft_id "
            "  JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "  WHERE so.status = 'Completed' "
            "    AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) >= DATE '2026-01-01' "
            "    AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "  LIMIT 1"
            ") "
            "UPDATE service_tariff st "
            "   SET currency = 'EUR' "
            "  FROM ord "
            " WHERE st.service_type_id = ord.service_type_id "
            "   AND st.wingspan_category = ord.wingspan_category "
            "   AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31');\n"
            + base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, "
            "  (SELECT st.id FROM service_tariff st "
            "    WHERE st.service_type_id = ord.service_type_id "
            "      AND st.wingspan_category = ord.wingspan_category "
            "      AND st.currency = 'EUR' "
            "      AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') LIMIT 1), "
            "  1, 100.00 FROM inv, ord;",
            "валюта тарифу",
        )
        # BP-19 #4: tariff effective period does NOT cover service order completion date (2024 tariff on 2026 order)
        self.assert_tx_fails(
            base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, "
            "  (SELECT st.id FROM service_tariff st "
            "    WHERE st.service_type_id = ord.service_type_id "
            "      AND st.wingspan_category = ord.wingspan_category "
            "      AND st.currency = 'USD' "
            "      AND ord.service_date NOT BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') LIMIT 1), "
            "  1, 100.00 FROM inv, ord;",
            "не діє на дату виконання наряду",
        )
        # Trigger 9: INSERT / UPDATE (move between invoices) / DELETE on invoice_line auto-recalculates invoice.total_amount (БП-16)
        out = self.assert_tx_ok(
            "WITH ord AS ("
            "  SELECT so.id AS order_id, so.service_type_id, so.quantity, a.airline_id, at.wingspan_category, "
            "         COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) AS service_date "
            "  FROM service_order so "
            "  JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "  JOIN aircraft a ON a.id = ft.aircraft_id "
            "  JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "  WHERE so.status = 'Completed' "
            "    AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "    AND EXISTS (SELECT 1 FROM handling_contract hc WHERE hc.airline_id = a.airline_id AND hc.status = 'Active') "
            "    AND EXISTS (SELECT 1 FROM service_tariff st "
            "                WHERE st.service_type_id = so.service_type_id "
            "                  AND st.wingspan_category = at.wingspan_category "
            "                  AND st.currency = 'USD' "
            "                  AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) "
            "                      BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31')) "
            "  LIMIT 1"
            ") "
            "INSERT INTO invoice (id, contract_id, issued_by_id, issue_date, due_date, currency, status) "
            "SELECT inv_id, "
            "       (SELECT hc.id FROM handling_contract hc, ord WHERE hc.airline_id = ord.airline_id AND hc.status = 'Active' LIMIT 1), "
            "       (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1), "
            "       '2026-12-10', '2027-01-10', 'USD', 'Draft' "
            "FROM ord CROSS JOIN (VALUES (999500), (999502)) AS ids(inv_id);\n"
            "INSERT INTO invoice_line (id, invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT 999501, 999500, so.id, st.id, so.quantity, st.unit_price "
            "FROM service_order so "
            "JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "JOIN aircraft a ON a.id = ft.aircraft_id "
            "JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "JOIN service_tariff st ON st.service_type_id = so.service_type_id "
            "  AND st.wingspan_category = at.wingspan_category "
            "  AND st.currency = 'USD' "
            "  AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) "
            "      BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') "
            "WHERE so.status = 'Completed' "
            "  AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "  AND a.airline_id = (SELECT hc.airline_id FROM invoice i JOIN handling_contract hc ON hc.id = i.contract_id WHERE i.id = 999500) "
            "ORDER BY st.valid_from DESC LIMIT 1;\n"
            "SELECT line_amount FROM invoice_line WHERE id = 999501;\n"
            "SELECT total_amount FROM invoice WHERE id = 999500;\n"
            "UPDATE invoice_line SET invoice_id = 999502 WHERE id = 999501;\n"
            "SELECT total_amount FROM invoice WHERE id = 999500;\n"
            "SELECT total_amount FROM invoice WHERE id = 999502;\n"
            "DELETE FROM invoice_line WHERE id = 999501;\n"
            "SELECT total_amount FROM invoice WHERE id = 999502;"
        )
        lines = out.splitlines()
        self.assertEqual(len(lines), 5, lines)
        expected_amt = lines[0]
        self.assertGreater(float(expected_amt), 0.0)
        self.assertEqual(lines, [expected_amt, expected_amt, "0.00", expected_amt, "0.00"])

        # Trigger 4 (БП-16): direct UPDATE invoice.total_amount under db_admin -> ERROR [БП-16]
        self.assert_tx_fails(
            "SET LOCAL ROLE db_admin;\n"
            "UPDATE invoice SET total_amount = 999999 WHERE id = (SELECT id FROM invoice LIMIT 1);",
            "БП-16",
        )

        # Trigger 4 (БП-16): direct INSERT INTO invoice with non-zero total_amount under db_admin -> ERROR [БП-16]
        self.assert_tx_fails(
            "SET LOCAL ROLE db_admin;\n"
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, total_amount, currency, status) "
            "VALUES ("
            "  (SELECT id FROM handling_contract WHERE status = 'Active' LIMIT 1), "
            "  (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id "
            "    JOIN employee e ON e.id = er.employee_id WHERE r.name = 'BillingManager' AND e.status = 'Active' LIMIT 1), "
            "  '2026-12-10', '2027-01-10', 500.00, 'USD', 'Draft'"
            ");",
            "БП-16",
        )

        # Trigger 10 (БП-16, statement-level): batch INSERT of multiple invoice_line rows keeps total_amount = SUM(line_amount)
        out_batch = self.assert_tx_ok(
            "WITH target_airline AS ("
            "  SELECT hc.id AS contract_id, hc.airline_id "
            "  FROM handling_contract hc "
            "  WHERE hc.status = 'Active' "
            "    AND ("
            "      SELECT COUNT(*) "
            "      FROM service_order so "
            "      JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "      JOIN aircraft a ON a.id = ft.aircraft_id "
            "      JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "      WHERE a.airline_id = hc.airline_id "
            "        AND so.status = 'Completed' "
            "        AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "        AND EXISTS (SELECT 1 FROM service_tariff st "
            "                    WHERE st.service_type_id = so.service_type_id "
            "                      AND st.wingspan_category = at.wingspan_category "
            "                      AND st.currency = 'USD' "
            "                      AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) "
            "                          BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31'))"
            "    ) >= 2 "
            "  LIMIT 1"
            ") "
            "INSERT INTO invoice (id, contract_id, issued_by_id, issue_date, due_date, currency, status) "
            "SELECT 999503, contract_id, "
            "       (SELECT er.employee_id FROM employee_role er JOIN role r ON r.id = er.role_id "
            "         JOIN employee e ON e.id = er.employee_id WHERE r.name = 'BillingManager' AND e.status = 'Active' LIMIT 1), "
            "       '2026-12-10', '2027-01-10', 'USD', 'Draft' "
            "FROM target_airline;\n"
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT 999503, so.id, st.id, so.quantity, st.unit_price "
            "FROM service_order so "
            "JOIN flight_turnaround ft ON ft.id = so.turnaround_id "
            "JOIN aircraft a ON a.id = ft.aircraft_id "
            "JOIN aircraft_type at ON at.id = a.aircraft_type_id "
            "JOIN LATERAL ("
            "  SELECT st.id, st.unit_price FROM service_tariff st "
            "  WHERE st.service_type_id = so.service_type_id "
            "    AND st.wingspan_category = at.wingspan_category "
            "    AND st.currency = 'USD' "
            "    AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) "
            "        BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') "
            "  ORDER BY st.valid_from DESC LIMIT 1"
            ") st ON TRUE "
            "WHERE so.status = 'Completed' "
            "  AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id) "
            "  AND a.airline_id = (SELECT hc.airline_id FROM invoice i JOIN handling_contract hc ON hc.id = i.contract_id WHERE i.id = 999503) "
            "ORDER BY so.id LIMIT 2;\n"
            "SELECT (SELECT COUNT(*) FROM invoice_line WHERE invoice_id = 999503), "
            "       (SELECT total_amount FROM invoice WHERE id = 999503), "
            "       (SELECT SUM(line_amount) FROM invoice_line WHERE invoice_id = 999503);"
        )
        batch_cnt, batch_inv_total, batch_lines_sum = out_batch.split("|")
        self.assertEqual(batch_cnt, "2")
        self.assertGreater(float(batch_inv_total), 0.0)
        self.assertEqual(batch_inv_total, batch_lines_sum)

        # Trigger 10 (БП-16, statement-level): desync when row recalc trigger is disabled -> ERROR [БП-16] (rolled back)
        self.assert_tx_fails(
            "ALTER TABLE invoice_line DISABLE TRIGGER trg_recalc_invoice_total;\n"
            + base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, st.id, ord.quantity, st.unit_price "
            "FROM inv, ord "
            "JOIN service_tariff st ON st.service_type_id = ord.service_type_id "
            "  AND st.wingspan_category = ord.wingspan_category "
            "  AND st.currency = 'USD' "
            "  AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') "
            "ORDER BY st.valid_from DESC LIMIT 1;",
            "БП-16",
        )

        # Trigger 8 (БП-17): INSERT INTO invoice_line with spoofed applied_unit_price -> ERROR [БП-17]
        self.assert_tx_fails(
            base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, st.id, ord.quantity, st.unit_price + 1.00 "
            "FROM inv, ord "
            "JOIN service_tariff st ON st.service_type_id = ord.service_type_id "
            "  AND st.wingspan_category = ord.wingspan_category "
            "  AND st.currency = 'USD' "
            "  AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') "
            "ORDER BY st.valid_from DESC LIMIT 1;",
            "БП-17",
        )

        # Trigger 8 (БП-17): INSERT INTO invoice_line with spoofed quantity -> ERROR [БП-17]
        self.assert_tx_fails(
            base_inv_with_order
            + "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "SELECT inv.id, ord.order_id, st.id, ord.quantity + 1.00, st.unit_price "
            "FROM inv, ord "
            "JOIN service_tariff st ON st.service_type_id = ord.service_type_id "
            "  AND st.wingspan_category = ord.wingspan_category "
            "  AND st.currency = 'USD' "
            "  AND ord.service_date BETWEEN st.valid_from AND COALESCE(st.valid_to, DATE '9999-12-31') "
            "ORDER BY st.valid_from DESC LIMIT 1;",
            "БП-17",
        )

        # Trigger 2 (БП-17): UPDATE service_order status after inclusion in invoice_line -> ERROR [БП-17]
        self.assert_tx_fails(
            "UPDATE service_order SET status = 'Cancelled' "
            "WHERE id = (SELECT service_order_id FROM invoice_line LIMIT 1);",
            "БП-17",
        )

        # Procedure sp_generate_invoice_for_contract under SET LOCAL ROLE billing_manager -> OK
        out_bm = self.assert_tx_ok(
            "DO $$\n"
            "DECLARE\n"
            "    v_contract_id  BIGINT;\n"
            "    v_service_date DATE;\n"
            "    v_billing_id   BIGINT;\n"
            "    v_invoice_id   BIGINT;\n"
            "    v_total        NUMERIC(14,2);\n"
            "BEGIN\n"
            "    SELECT hc.id,\n"
            "           COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)\n"
            "      INTO v_contract_id, v_service_date\n"
            "      FROM service_order so\n"
            "      JOIN flight_turnaround ft ON ft.id = so.turnaround_id\n"
            "      JOIN aircraft a ON a.id = ft.aircraft_id\n"
            "      JOIN aircraft_type at ON at.id = a.aircraft_type_id\n"
            "      JOIN handling_contract hc ON hc.airline_id = a.airline_id AND hc.status = 'Active'\n"
            "     WHERE so.status = 'Completed'\n"
            "       AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id)\n"
            "       AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)\n"
            "           BETWEEN hc.valid_from AND hc.valid_to\n"
            "       AND EXISTS (SELECT 1 FROM fn_get_active_tariff(\n"
            "               so.service_type_id,\n"
            "               at.wingspan_category,\n"
            "               COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)))\n"
            "     LIMIT 1;\n"
            "\n"
            "    SELECT er.employee_id\n"
            "      INTO v_billing_id\n"
            "      FROM employee_role er\n"
            "      JOIN role r ON r.id = er.role_id\n"
            "      JOIN employee e ON e.id = er.employee_id\n"
            "     WHERE r.name = 'BillingManager' AND e.status = 'Active'\n"
            "     LIMIT 1;\n"
            "\n"
            "    SET LOCAL ROLE billing_manager;\n"
            "    CALL sp_generate_invoice_for_contract(v_contract_id, v_service_date, v_service_date, v_billing_id, v_invoice_id);\n"
            "    RESET ROLE;\n"
            "\n"
            "    SELECT total_amount INTO v_total FROM invoice WHERE id = v_invoice_id;\n"
            "    IF v_invoice_id IS NULL OR v_total <= 0 THEN\n"
            "        RAISE EXCEPTION 'Expected generated invoice with total > 0, got id=% total=%', v_invoice_id, v_total;\n"
            "    END IF;\n"
            "END $$;"
        )
        self.assertEqual(out_bm, "")

    def test_5_2_3_all_6_functions_return_non_empty_results(self) -> None:
        res = run_psql(
            "SELECT "
            "(SELECT COUNT(*) FROM fn_get_active_tariff((SELECT id FROM service_type LIMIT 1), 'C', DATE '2026-06-01')), "
            "(SELECT COUNT(*) FROM fn_find_available_stands((SELECT id FROM aircraft LIMIT 1), TIMESTAMPTZ '2026-12-29 10:00+00', TIMESTAMPTZ '2026-12-29 12:00+00')), "
            "(SELECT fn_calculate_turnaround_cost((SELECT turnaround_id FROM service_order WHERE status <> 'Cancelled' LIMIT 1)) > 0), "
            "(SELECT COUNT(*) FROM fn_get_expiring_permits_and_inspections(1000)), "
            "(SELECT COUNT(*) FROM fn_airline_delay_stats(NULL, DATE '2024-01-01', DATE '2026-12-31')), "
            "(SELECT COUNT(*) FROM fn_equipment_utilization_rate(TIMESTAMPTZ '2026-01-01 00:00+00', TIMESTAMPTZ '2026-12-31 23:59+00'));"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        parts = res.stdout.strip().split("|")
        self.assertEqual(len(parts), 6, res.stdout)
        self.assertGreater(int(parts[0]), 0, "fn_get_active_tariff returned 0 rows")
        self.assertGreater(int(parts[1]), 0, "fn_find_available_stands returned 0 rows")
        self.assertEqual(parts[2], "t", "fn_calculate_turnaround_cost did not return > 0")
        self.assertGreater(int(parts[3]), 0, "fn_get_expiring_permits_and_inspections returned 0 rows")
        self.assertGreater(int(parts[4]), 0, "fn_airline_delay_stats returned 0 rows")
        self.assertGreater(int(parts[5]), 0, "fn_equipment_utilization_rate returned 0 rows")

    def test_5_2_3_all_5_procedures_end_to_end_business_flow(self) -> None:
        out = self.assert_tx_ok(
            "DO $$\n"
            "DECLARE\n"
            "    v_aircraft_id     BIGINT;\n"
            "    v_airline_id      BIGINT;\n"
            "    v_wingspan        VARCHAR(1);\n"
            "    v_contract_id     BIGINT;\n"
            "    v_stype_id        BIGINT;\n"
            "    v_dispatcher_id   BIGINT;\n"
            "    v_billing_id      BIGINT;\n"
            "    v_emp_id          BIGINT;\n"
            "    v_eq_id           BIGINT;\n"
            "    v_delay_code_id   BIGINT;\n"
            "    v_default_party   VARCHAR(30);\n"
            "    v_turnaround_id   BIGINT;\n"
            "    v_order_id        BIGINT;\n"
            "    v_incident_id     BIGINT;\n"
            "    v_invoice_id      BIGINT;\n"
            "    v_inv_total       NUMERIC(14,2);\n"
            "    v_est_cost        NUMERIC(14,2);\n"
            "    v_actual_party    VARCHAR(30);\n"
            "    v_engine_hrs      NUMERIC(6,2);\n"
            "BEGIN\n"
            "    SELECT a.id, a.airline_id, at.wingspan_category\n"
            "      INTO v_aircraft_id, v_airline_id, v_wingspan\n"
            "      FROM aircraft a JOIN aircraft_type at ON at.id = a.aircraft_type_id\n"
            "     LIMIT 1;\n"
            "\n"
            "    SELECT id INTO v_contract_id FROM handling_contract WHERE airline_id = v_airline_id AND status = 'Active' LIMIT 1;\n"
            "    SELECT id INTO v_stype_id FROM service_type LIMIT 1;\n"
            "    SELECT er.employee_id INTO v_dispatcher_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'Dispatcher' LIMIT 1;\n"
            "    SELECT er.employee_id INTO v_billing_id FROM employee_role er JOIN role r ON r.id = er.role_id WHERE r.name = 'BillingManager' LIMIT 1;\n"
            "\n"
            "    SELECT eq.id INTO v_eq_id\n"
            "      FROM equipment eq\n"
            "      JOIN equipment_type et ON et.id = eq.equipment_type_id\n"
            "     WHERE eq.status = 'Serviceable'\n"
            "       AND EXISTS (SELECT 1 FROM equipment_inspection ei WHERE ei.equipment_id = eq.id AND ei.result = 'Passed' AND ei.valid_until >= DATE '2026-12-29')\n"
            "     LIMIT 1;\n"
            "\n"
            "    SELECT e.id INTO v_emp_id\n"
            "      FROM employee e\n"
            "      JOIN employee_role er ON er.employee_id = e.id\n"
            "      JOIN role r ON r.id = er.role_id\n"
            "     WHERE e.status = 'Active'\n"
            "       AND e.permit_category = 'L4_FUEL_DEICE'\n"
            "       AND e.permit_valid_until >= DATE '2026-12-29'\n"
            "       AND r.name IN ('RampAgent','EquipmentOperator','RampSupervisor')\n"
            "     LIMIT 1;\n"
            "\n"
            "    SELECT id, default_responsible_party INTO v_delay_code_id, v_default_party FROM delay_code LIMIT 1;\n"
            "\n"
            "    -- 1. Schedule turnaround (auto-assign stand)\n"
            "    CALL sp_schedule_turnaround(v_aircraft_id, NULL, 'E2E101', 'E2E102', '2026-12-29 10:00+00', '2026-12-29 12:00+00', 'Scheduled', v_turnaround_id);\n"
            "    IF v_turnaround_id IS NULL THEN RAISE EXCEPTION 'sp_schedule_turnaround returned NULL'; END IF;\n"
            "\n"
            "    -- 2. Create service order with equipment and crew\n"
            "    CALL sp_create_service_order_with_resources(\n"
            "        v_turnaround_id, v_stype_id, v_dispatcher_id,\n"
            "        '2026-12-29 10:15+00', '2026-12-29 10:45+00',\n"
            "        1.0, ARRAY[v_emp_id], ARRAY[v_eq_id], 'E2E order', v_order_id\n"
            "    );\n"
            "    IF v_order_id IS NULL THEN RAISE EXCEPTION 'sp_create_service_order_with_resources returned NULL'; END IF;\n"
            "\n"
            "    -- 3. Complete service order\n"
            "    CALL sp_complete_service_order(v_order_id, '2026-12-29 10:16+00', '2026-12-29 10:44+00', 2.50, 0.47, 'Completed E2E');\n"
            "    SELECT engine_hours_used INTO v_engine_hrs FROM equipment_assignment WHERE service_order_id = v_order_id LIMIT 1;\n"
            "    IF v_engine_hrs <> 0.47 THEN RAISE EXCEPTION 'Expected engine_hours_used=0.47, got %', v_engine_hrs; END IF;\n"
            "\n"
            "    -- 4. Register delay incident with default_responsible_party\n"
            "    CALL sp_register_delay_incident(v_turnaround_id, v_delay_code_id, v_dispatcher_id, 14::SMALLINT, v_order_id, NULL, 'E2E delay', v_incident_id);\n"
            "    SELECT responsible_party INTO v_actual_party FROM delay_incident WHERE id = v_incident_id;\n"
            "    IF v_actual_party <> v_default_party THEN RAISE EXCEPTION 'Expected party %, got %', v_default_party, v_actual_party; END IF;\n"
            "\n"
            "    -- 5. Generate invoice for contract on 2026-12-29 (isolated day)\n"
            "    CALL sp_generate_invoice_for_contract(v_contract_id, DATE '2026-12-29', DATE '2026-12-29', v_billing_id, v_invoice_id);\n"
            "    SELECT total_amount INTO v_inv_total FROM invoice WHERE id = v_invoice_id;\n"
            "    v_est_cost := fn_calculate_turnaround_cost(v_turnaround_id);\n"
            "    IF v_inv_total <= 0 OR v_inv_total < v_est_cost THEN\n"
            "        RAISE EXCEPTION 'Unexpected invoice total % vs turnaround cost %', v_inv_total, v_est_cost;\n"
            "    END IF;\n"
            "    RAISE NOTICE 'E2E_OK total=%', v_inv_total;\n"
            "END $$;"
        )
        self.assertEqual(out, "")  # DO block succeeded with no errors

    def test_5_2_3_grant_execute_role_permissions(self) -> None:
        # analytics_viewer: cannot call fn_get_expiring_permits_and_inspections or any sp_*
        self.assert_tx_fails(
            "SET LOCAL ROLE analytics_viewer;\nSELECT * FROM fn_get_expiring_permits_and_inspections(30);",
            "permission denied",
        )
        self.assert_tx_fails(
            "SET LOCAL ROLE analytics_viewer;\nCALL sp_schedule_turnaround(1, 1, 'PS1', 'PS2', '2026-12-29 10:00+00', '2026-12-29 12:00+00');",
            "permission denied",
        )
        self.assert_tx_fails(
            "SET LOCAL ROLE analytics_viewer;\nCALL sp_create_service_order_with_resources(1, 1, 1, '2026-12-29 10:00+00', '2026-12-29 10:30+00', 1, NULL, NULL);",
            "permission denied",
        )
        self.assert_tx_fails(
            "SET LOCAL ROLE analytics_viewer;\nCALL sp_complete_service_order(1, '2026-12-29 10:00+00', '2026-12-29 10:30+00', 1);",
            "permission denied",
        )
        self.assert_tx_fails(
            "SET LOCAL ROLE analytics_viewer;\n"
            "CALL sp_generate_invoice_for_contract(1::BIGINT, DATE '2026-12-01', DATE '2026-12-31', 1::BIGINT, NULL);",
            "permission denied",
        )
        self.assert_tx_fails(
            "SET LOCAL ROLE analytics_viewer;\nCALL sp_register_delay_incident(1, 1, 1, 10::SMALLINT);",
            "permission denied",
        )

        # handling_dispatcher: cannot call sp_generate_invoice_for_contract
        self.assert_tx_fails(
            "SET LOCAL ROLE handling_dispatcher;\n"
            "CALL sp_generate_invoice_for_contract(1::BIGINT, DATE '2026-12-01', DATE '2026-12-31', 1::BIGINT, NULL);",
            "permission denied",
        )

        # ramp_supervisor: CAN call sp_complete_service_order and sp_register_delay_incident
        self.assert_tx_ok(
            "DO $$\n"
            "DECLARE\n"
            "    v_ord_id BIGINT;\n"
            "    v_turn_id BIGINT;\n"
            "    v_emp_id BIGINT;\n"
            "    v_dc_id BIGINT;\n"
            "    v_inc_id BIGINT;\n"
            "BEGIN\n"
            "    SELECT id, turnaround_id INTO v_ord_id, v_turn_id FROM service_order WHERE status = 'Planned' LIMIT 1;\n"
            "    SELECT id INTO v_emp_id FROM employee WHERE status = 'Active' LIMIT 1;\n"
            "    SELECT id INTO v_dc_id FROM delay_code LIMIT 1;\n"
            "    SET LOCAL ROLE ramp_supervisor;\n"
            "    CALL sp_complete_service_order(v_ord_id, '2026-12-20 10:00+00', '2026-12-20 10:20+00', 1.0, NULL, 'Supervisor OK');\n"
            "    CALL sp_register_delay_incident(v_turn_id, v_dc_id, v_emp_id, 8::SMALLINT, v_ord_id, NULL, 'Supervisor delay', v_inc_id);\n"
            "    RESET ROLE;\n"
            "END $$;"
        )

    def test_5_2_4_all_4_views_non_empty_and_role_grants(self) -> None:
        res_cnt = run_psql(
            "SELECT "
            "(SELECT COUNT(*) FROM vw_active_turnaround_board), "
            "(SELECT COUNT(*) FROM vw_gse_compliance_status), "
            "(SELECT COUNT(*) FROM vw_airline_billing_summary), "
            "(SELECT COUNT(*) FROM mv_delay_analytics_summary);"
        )
        self.assertEqual(res_cnt.returncode, 0, res_cnt.stderr)
        counts = [int(x) for x in res_cnt.stdout.strip().split("|")]
        for view_name, cnt in zip(
            (
                "vw_active_turnaround_board",
                "vw_gse_compliance_status",
                "vw_airline_billing_summary",
                "mv_delay_analytics_summary",
            ),
            counts,
        ):
            self.assertGreater(cnt, 0, f"View {view_name} returned 0 rows")

        # analytics_viewer reads all 4 views
        self.assert_tx_ok(
            "SET LOCAL ROLE analytics_viewer;\n"
            "SELECT COUNT(*) FROM vw_active_turnaround_board;\n"
            "SELECT COUNT(*) FROM vw_gse_compliance_status;\n"
            "SELECT COUNT(*) FROM vw_airline_billing_summary;\n"
            "SELECT COUNT(*) FROM mv_delay_analytics_summary;"
        )

        # billing_manager cannot read vw_gse_compliance_status
        self.assert_tx_fails(
            "SET LOCAL ROLE billing_manager;\nSELECT COUNT(*) FROM vw_gse_compliance_status;",
            "permission denied",
        )

        # handling_dispatcher and ramp_supervisor cannot read vw_airline_billing_summary
        self.assert_tx_fails(
            "SET LOCAL ROLE handling_dispatcher;\nSELECT COUNT(*) FROM vw_airline_billing_summary;",
            "permission denied",
        )
        self.assert_tx_fails(
            "SET LOCAL ROLE ramp_supervisor;\nSELECT COUNT(*) FROM vw_airline_billing_summary;",
            "permission denied",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
