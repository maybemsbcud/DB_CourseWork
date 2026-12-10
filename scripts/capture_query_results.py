#!/usr/bin/env python3
"""
Генератор знімка результатів запитів і програмних об'єктів БД (Фаза 9).
Виконує всі 22 запити Q01–Q22 із sql/07_queries.sql у CSV-режимі, 6 функцій (fn_*),
4 представлення (vw_*, mv_*) та 5 процедур (sp_*) у відкатуваній транзакції BEGIN..ROLLBACK,
і зберігає табличні результати (до 10 перших рядків + точний row_count) у docs/query_results_snapshot.md.
"""

from __future__ import annotations

import csv
import io
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

QUERY_HEADER_RE = re.compile(r"^--\s*(Q\d{2})\s*\|\s*(.+)$")


@dataclass
class ParsedQuery:
    code: str
    purpose: str
    rules: str
    description: str
    sql: str


def load_pg_env(root_dir: Path) -> dict[str, str]:
    """Формує середовище підключення до PostgreSQL з env або .env / .env.example."""
    dotenv_vals: dict[str, str] = {}
    for fname in (".env.example", ".env"):
        fpath = root_dir / fname
        if fpath.exists():
            for raw in fpath.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                dotenv_vals[k.strip()] = v.strip()

    env = os.environ.copy()
    env.setdefault("PGHOST", "127.0.0.1")
    env.setdefault("PGPORT", dotenv_vals.get("POSTGRES_PORT", "5433"))
    env.setdefault("PGDATABASE", dotenv_vals.get("POSTGRES_DB", "airport_ground_handling"))
    env.setdefault("PGUSER", dotenv_vals.get("POSTGRES_USER", "postgres"))
    env.setdefault(
        "PGPASSWORD",
        dotenv_vals.get("POSTGRES_PASSWORD", "postgres_dev_password_change_me"),
    )
    return env


def parse_queries_file(queries_path: Path) -> list[ParsedQuery]:
    """Парсить sql/07_queries.sql за маркером `-- QXX | ...` без наївного .split(';')."""
    lines = queries_path.read_text(encoding="utf-8").splitlines()
    queries: list[ParsedQuery] = []
    current_meta: tuple[str, str, str, str] | None = None
    current_lines: list[str] = []

    def finalize_current() -> None:
        if current_meta is None:
            return
        body = list(current_lines)
        while body:
            stripped = body[-1].strip()
            if stripped == "" or stripped.startswith("--"):
                body.pop()
            else:
                break
        sql_text = "\n".join(body).strip()
        if sql_text.endswith(";"):
            sql_text = sql_text[:-1].strip()
        code, purpose, rules, desc = current_meta
        queries.append(
            ParsedQuery(
                code=code,
                purpose=purpose,
                rules=rules,
                description=desc,
                sql=sql_text,
            )
        )

    for line in lines:
        m = QUERY_HEADER_RE.match(line.strip())
        if m:
            finalize_current()
            code = m.group(1)
            meta_raw = m.group(2)
            purpose = ""
            rules = ""
            desc = ""
            for part in meta_raw.split("|"):
                p = part.strip()
                if p.startswith("Призначення:"):
                    purpose = p.split(":", 1)[1].strip()
                elif p.startswith("Бізнес-правила:"):
                    rules = p.split(":", 1)[1].strip()
                elif p.startswith("Опис:"):
                    desc = p.split(":", 1)[1].strip()
            current_meta = (code, purpose, rules, desc)
            current_lines = []
        elif current_meta is not None:
            current_lines.append(line)

    finalize_current()
    return queries


def run_psql_csv(env: dict[str, str], sql_input: str) -> tuple[list[str], list[list[str]]]:
    """Виконує SQL через `psql --csv` і повертає (headers, rows)."""
    res = subprocess.run(
        ["psql", "-X", "-q", "--csv", "-v", "ON_ERROR_STOP=1"],
        env=env,
        input=sql_input,
        capture_output=True,
        text=True,
        check=True,
    )
    reader = csv.reader(io.StringIO(res.stdout))
    parsed = list(reader)
    if not parsed:
        return [], []
    return parsed[0], parsed[1:]


def md_escape(val: str) -> str:
    """Екранує символи Markdown-таблиці та переноси рядків."""
    cleaned = val.replace("\r\n", " ").replace("\n", " ").replace("|", "\\|").strip()
    if len(cleaned) > 120:
        cleaned = cleaned[:117] + "..."
    return cleaned


def render_markdown_table(headers: list[str], rows: list[list[str]], max_rows: int = 10) -> str:
    """Рендерить до max_rows рядків у вигляді Markdown-таблиці."""
    if not headers:
        return "_Порожній результат (0 колонок)._"
    preview = rows[:max_rows]
    lines = [
        "| " + " | ".join(md_escape(h) for h in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    if not preview:
        lines.append("| " + " | ".join("—" for _ in headers) + " |")
    else:
        for r in preview:
            padded = list(r) + [""] * max(0, len(headers) - len(r))
            lines.append("| " + " | ".join(md_escape(c) for c in padded[:len(headers)]) + " |")
    return "\n".join(lines)


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    queries_path = root_dir / "sql" / "07_queries.sql"
    out_path = root_dir / "docs" / "query_results_snapshot.md"

    if not queries_path.exists():
        raise FileNotFoundError(f"Не знайдено {queries_path}")

    env = load_pg_env(root_dir)
    queries = parse_queries_file(queries_path)
    if len(queries) != 22:
        raise RuntimeError(f"Очікувалося 22 запити Q01–Q22, знайдено {len(queries)}")

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    md: list[str] = [
        "# Знімок результатів запитів, функцій, представлень та процедур (Фаза 9)",
        "",
        f"**Згенеровано:** `{generated_at}`  ",
        "**БД:** `airport_ground_handling` (`PostgreSQL 16`)  ",
        "**Примітка:** У таблицях показано перші до 10 рядків; `row_count` відображає точну кількість рядків результату. Виклики процедур виконано в атомарній транзакції з `ROLLBACK` без зміни еталонних 126 534 рядків.",
        "",
        "---",
        "",
        "## 1. Аналітичні запити `Q01`–`Q22` (`sql/07_queries.sql`)",
        "",
    ]

    # -------------------------------------------------------------------------
    # 1. Запити Q01–Q22
    # -------------------------------------------------------------------------
    summary_rows: list[list[str]] = []
    for q in queries:
        headers, rows = run_psql_csv(env, f"{q.sql};\n")
        cnt = len(rows)
        summary_rows.append([q.code, q.purpose, q.rules or "—", str(cnt)])

        md.extend([
            f"### {q.code}: {q.purpose}",
            "",
            f"- **Бізнес-правила:** {q.rules or '—'}",
            f"- **Опис:** {q.description or '—'}",
            f"- **Кількість рядків (`row_count`):** `{cnt}`",
            "",
            render_markdown_table(headers, rows, max_rows=10),
            "",
        ])

    # Вставляємо зведену таблицю одразу після заголовка розділу 1
    summary_md = [
        "| Код | Призначення | Бізнес-правила | `row_count` |",
        "|---|---|---|---:|",
    ] + [f"| **{r[0]}** | {md_escape(r[1])} | {md_escape(r[2])} | {r[3]} |" for r in summary_rows] + [""]
    insert_idx = md.index("## 1. Аналітичні запити `Q01`–`Q22` (`sql/07_queries.sql`)") + 2
    md[insert_idx:insert_idx] = summary_md

    # -------------------------------------------------------------------------
    # 2. Збережені функції (6 функцій fn_*)
    # -------------------------------------------------------------------------
    md.extend(["---", "", "## 2. Збережені функції (`sql/05_functions_procedures.sql`)", ""])

    functions_spec: list[tuple[str, str]] = [
        (
            "fn_get_active_tariff",
            "SELECT * FROM fn_get_active_tariff((SELECT id FROM service_type ORDER BY id LIMIT 1), 'E', DATE '2026-06-01');",
        ),
        (
            "fn_find_available_stands",
            "SELECT * FROM fn_find_available_stands((SELECT id FROM aircraft WHERE status = 'Active' ORDER BY id LIMIT 1), TIMESTAMPTZ '2026-12-29 10:00+00', TIMESTAMPTZ '2026-12-29 12:00+00');",
        ),
        (
            "fn_calculate_turnaround_cost",
            "SELECT ft.id AS turnaround_id, ft.arrival_flight_number, fn_calculate_turnaround_cost(ft.id) AS total_cost "
            "FROM flight_turnaround ft "
            "WHERE ft.status <> 'Cancelled' "
            "  AND EXISTS (SELECT 1 FROM service_order so WHERE so.turnaround_id = ft.id AND so.status <> 'Cancelled') "
            "ORDER BY ft.id LIMIT 10;",
        ),
        (
            "fn_get_expiring_permits_and_inspections",
            "SELECT * FROM fn_get_expiring_permits_and_inspections(1000);",
        ),
        (
            "fn_airline_delay_stats",
            "SELECT * FROM fn_airline_delay_stats(NULL, DATE '2024-01-01', DATE '2026-12-31');",
        ),
        (
            "fn_equipment_utilization_rate",
            "SELECT * FROM fn_equipment_utilization_rate(TIMESTAMPTZ '2026-11-01 00:00+00', TIMESTAMPTZ '2026-11-15 00:00+00');",
        ),
    ]

    for fn_name, fn_sql in functions_spec:
        headers, rows = run_psql_csv(env, fn_sql + "\n")
        md.extend([
            f"### `{fn_name}`",
            "",
            f"- **Кількість рядків (`row_count`):** `{len(rows)}`",
            "",
            render_markdown_table(headers, rows, max_rows=10),
            "",
        ])

    # -------------------------------------------------------------------------
    # 3. Представлення (4 представлення: 3 VIEW + 1 MATERIALIZED VIEW)
    # -------------------------------------------------------------------------
    md.extend(["---", "", "## 3. Представлення та матеріалізоване представлення (`sql/06_views.sql`)", ""])

    views_list = [
        "vw_active_turnaround_board",
        "vw_gse_compliance_status",
        "vw_airline_billing_summary",
        "mv_delay_analytics_summary",
    ]
    for v_name in views_list:
        _, cnt_rows = run_psql_csv(env, f"SELECT COUNT(*) AS total_rows FROM {v_name};\n")
        total_cnt = cnt_rows[0][0] if cnt_rows else "0"
        headers, rows = run_psql_csv(env, f"SELECT * FROM {v_name} LIMIT 10;\n")
        md.extend([
            f"### `{v_name}`",
            "",
            f"- **Загальна кількість рядків (`COUNT(*)`):** `{total_cnt}`",
            "",
            render_markdown_table(headers, rows, max_rows=10),
            "",
        ])

    # -------------------------------------------------------------------------
    # 4. Збережені процедури (5 процедур sp_* у відкатуваній транзакції)
    # -------------------------------------------------------------------------
    md.extend([
        "---",
        "",
        "## 4. Збережені процедури (наскрізний сценарій у відкатуваній транзакції `BEGIN ... ROLLBACK`)",
        "",
    ])

    proc_tx_sql = """
BEGIN;
CREATE TEMP TABLE _sp_snapshot_log (
    step_no INT,
    procedure_name TEXT,
    returned_values TEXT,
    db_verification TEXT
) ON COMMIT DROP;

DO $$
DECLARE
    v_aircraft_id   BIGINT;
    v_airline_id    BIGINT;
    v_contract_id   BIGINT;
    v_stype_id      BIGINT;
    v_dispatcher_id BIGINT;
    v_billing_id    BIGINT;
    v_emp_id        BIGINT;
    v_eq_id         BIGINT;
    v_delay_code_id BIGINT;
    v_turnaround_id BIGINT;
    v_order_id      BIGINT;
    v_incident_id   BIGINT;
    v_invoice_id    BIGINT;
    v_inv_total     NUMERIC(14,2);
    v_inv_lines     INT;
    v_order_status  VARCHAR(20);
    v_party         VARCHAR(30);
BEGIN
    SELECT a.id, a.airline_id
      INTO v_aircraft_id, v_airline_id
      FROM aircraft a
     WHERE a.status = 'Active'
     ORDER BY a.id
     LIMIT 1;

    SELECT hc.id
      INTO v_contract_id
      FROM handling_contract hc
     WHERE hc.status = 'Active'
       AND EXISTS (
           SELECT 1
             FROM service_order so
             JOIN flight_turnaround ft ON ft.id = so.turnaround_id
             JOIN aircraft a ON a.id = ft.aircraft_id
            WHERE a.airline_id = hc.airline_id
              AND so.status = 'Completed'
              AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)
                  BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
              AND NOT EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = so.id)
       )
     ORDER BY hc.id
     LIMIT 1;

    SELECT id INTO v_stype_id FROM service_type ORDER BY id LIMIT 1;
    SELECT er.employee_id INTO v_dispatcher_id
      FROM employee_role er JOIN role r ON r.id = er.role_id
      JOIN employee e ON e.id = er.employee_id
     WHERE r.name = 'Dispatcher' AND e.status = 'Active' ORDER BY e.id LIMIT 1;
    SELECT er.employee_id INTO v_billing_id
      FROM employee_role er JOIN role r ON r.id = er.role_id
      JOIN employee e ON e.id = er.employee_id
     WHERE r.name = 'BillingManager' AND e.status = 'Active' ORDER BY e.id LIMIT 1;

    SELECT eq.id INTO v_eq_id
      FROM equipment eq
     WHERE eq.status = 'Serviceable'
       AND EXISTS (
           SELECT 1 FROM equipment_inspection ei
            WHERE ei.equipment_id = eq.id AND ei.result = 'Passed' AND ei.valid_until >= DATE '2026-12-29'
       )
     ORDER BY eq.id LIMIT 1;

    SELECT e.id INTO v_emp_id
      FROM employee e
      JOIN employee_role er ON er.employee_id = e.id
      JOIN role r ON r.id = er.role_id
     WHERE e.status = 'Active'
       AND e.permit_category = 'L4_FUEL_DEICE'
       AND e.permit_valid_until >= DATE '2026-12-29'
       AND r.name IN ('RampAgent','EquipmentOperator','RampSupervisor')
     ORDER BY e.id LIMIT 1;

    SELECT id INTO v_delay_code_id FROM delay_code ORDER BY id LIMIT 1;

    CALL sp_schedule_turnaround(
        v_aircraft_id, NULL, 'SNP101', 'SNP102',
        '2026-12-29 10:00+00', '2026-12-29 12:00+00', 'Scheduled', v_turnaround_id
    );
    INSERT INTO _sp_snapshot_log VALUES (
        1, 'sp_schedule_turnaround',
        'p_turnaround_id=' || v_turnaround_id,
        'flight_turnaround створено (aircraft_id=' || v_aircraft_id || ')'
    );

    CALL sp_create_service_order_with_resources(
        v_turnaround_id, v_stype_id, v_dispatcher_id,
        '2026-12-29 10:15+00', '2026-12-29 10:45+00', 1.00,
        ARRAY[v_emp_id], ARRAY[v_eq_id], 'Snapshot test', v_order_id
    );
    INSERT INTO _sp_snapshot_log VALUES (
        2, 'sp_create_service_order_with_resources',
        'p_service_order_id=' || v_order_id,
        'service_order + crew_assignment(emp=' || v_emp_id || ') + equipment_assignment(eq=' || v_eq_id || ')'
    );

    CALL sp_complete_service_order(
        v_order_id, '2026-12-29 10:16+00', '2026-12-29 10:44+00', 1.00, 0.45, 'Completed in snapshot'
    );
    SELECT status INTO v_order_status FROM service_order WHERE id = v_order_id;
    INSERT INTO _sp_snapshot_log VALUES (
        3, 'sp_complete_service_order',
        'p_service_order_id=' || v_order_id,
        'status=' || v_order_status || ', engine_hours=0.45'
    );

    CALL sp_register_delay_incident(
        v_turnaround_id, v_delay_code_id, v_dispatcher_id,
        12::SMALLINT, v_order_id, NULL, 'Snapshot delay', v_incident_id
    );
    SELECT responsible_party INTO v_party FROM delay_incident WHERE id = v_incident_id;
    INSERT INTO _sp_snapshot_log VALUES (
        4, 'sp_register_delay_incident',
        'p_incident_id=' || v_incident_id,
        'auto responsible_party=' || v_party
    );

    CALL sp_generate_invoice_for_contract(
        v_contract_id, DATE '2026-12-01', DATE '2026-12-31', v_billing_id, v_invoice_id
    );
    SELECT i.total_amount, (SELECT COUNT(*) FROM invoice_line il WHERE il.invoice_id = i.id)
      INTO v_inv_total, v_inv_lines
      FROM invoice i WHERE i.id = v_invoice_id;
    INSERT INTO _sp_snapshot_log VALUES (
        5, 'sp_generate_invoice_for_contract',
        'p_invoice_id=' || v_invoice_id,
        'contract_id=' || v_contract_id || ', lines=' || v_inv_lines || ', total_amount=' || v_inv_total
    );
END $$;

SELECT step_no, procedure_name, returned_values, db_verification
  FROM _sp_snapshot_log
 ORDER BY step_no;
ROLLBACK;
"""
    sp_headers, sp_rows = run_psql_csv(env, proc_tx_sql)
    _, ft_chk = run_psql_csv(env, "SELECT COUNT(*) AS flight_turnaround_rows FROM flight_turnaround;\n")
    ft_cnt = ft_chk[0][0] if ft_chk else "?"

    md.append(render_markdown_table(sp_headers, sp_rows, max_rows=10))
    md.extend([
        "",
        f"- **Перевірка відкату (`ROLLBACK`):** у `flight_turnaround` після завершення транзакції залишилось `{ft_cnt}` рядків.",
        "",
    ])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"Captured {len(queries)} queries, {len(functions_spec)} functions, {len(views_list)} views, {len(sp_rows)} procedures -> {out_path}")


if __name__ == "__main__":
    main()
