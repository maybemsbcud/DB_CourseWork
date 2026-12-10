#!/usr/bin/env python3
"""
Бенчмарк оптимізації запитів PostgreSQL 16 (Фаза 8): «До» vs «Після» 9 вторинних індексів.
Витягує запити Q04, Q08, Q11, Q16, Q03 із sql/07_queries.sql за маркером `-- QXX |`,
виконує 1 warm-up + 3 заміри EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) + 1 текстовий план,
зберігає результати у data/benchmark_results.json та docs/optimization_report.md.
"""

from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

BENCHMARK_QUERY_CODES = ["Q04", "Q08", "Q11", "Q16", "Q03"]

SECONDARY_INDEXES = [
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

QUERY_HEADER_RE = re.compile(r"^--\s*(Q\d{2})\s*\|\s*(.+)$")
SCAN_NODE_TYPES = {
    "Seq Scan",
    "Parallel Seq Scan",
    "Index Scan",
    "Index Only Scan",
    "Bitmap Heap Scan",
    "Bitmap Index Scan",
}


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


def parse_queries_file(queries_path: Path) -> dict[str, ParsedQuery]:
    """Парсить sql/07_queries.sql за маркером `-- QXX | ...` без наївного .split(';')."""
    lines = queries_path.read_text(encoding="utf-8").splitlines()
    queries: dict[str, ParsedQuery] = {}
    current_meta: tuple[str, str, str, str] | None = None
    current_lines: list[str] = []

    def finalize_current() -> None:
        if current_meta is None:
            return
        body = list(current_lines)
        # Відкидаємо хвостові порожні рядки та розділові коментарі після фінальної ';'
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
        queries[code] = ParsedQuery(
            code=code,
            purpose=purpose,
            rules=rules,
            description=desc,
            sql=sql_text,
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


def run_psql(env: dict[str, str], sql_input: str | None = None, args: list[str] | None = None) -> str:
    """Виконує SQL через psql із перевіркою коду повернення."""
    cmd = ["psql", "-X", "-v", "ON_ERROR_STOP=1"]
    if args:
        cmd.extend(args)
    res = subprocess.run(
        cmd,
        env=env,
        input=sql_input,
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def extract_scan_nodes(plan_node: dict[str, object], out: list[str]) -> None:
    """Рекурсивно збирає вузли сканування таблиць/індексів із JSON-плану PostgreSQL."""
    ntype = str(plan_node.get("Node Type", ""))
    if ntype in SCAN_NODE_TYPES:
        rel = plan_node.get("Relation Name")
        idx = plan_node.get("Index Name")
        if idx and rel:
            out.append(f"{ntype} ({idx} on {rel})")
        elif idx:
            out.append(f"{ntype} ({idx})")
        elif rel:
            out.append(f"{ntype} ({rel})")
        else:
            out.append(ntype)
    for child in plan_node.get("Plans", []) or []:  # type: ignore[union-attr]
        if isinstance(child, dict):
            extract_scan_nodes(child, out)


def measure_query(env: dict[str, str], query_sql: str) -> dict[str, object]:
    """Проганяє 1 warm-up + 3 JSON EXPLAIN + 1 текстовий EXPLAIN для одного запиту."""
    explain_json_sql = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)\n{query_sql};\n"
    explain_text_sql = f"EXPLAIN (ANALYZE, BUFFERS)\n{query_sql};\n"

    # 1 warm-up
    run_psql(env, sql_input=explain_json_sql, args=["-A", "-t", "-q"])

    runs: list[dict[str, object]] = []
    scan_nodes_ref: list[str] = []
    for _ in range(3):
        raw_json = run_psql(env, sql_input=explain_json_sql, args=["-A", "-t", "-q"])
        parsed = json.loads(raw_json)
        root = parsed[0]
        plan = root["Plan"]
        exec_ms = float(root["Execution Time"])
        plan_ms = float(root["Planning Time"])
        hit = int(plan.get("Shared Hit Blocks", 0))
        read = int(plan.get("Shared Read Blocks", 0))
        scans: list[str] = []
        extract_scan_nodes(plan, scans)
        if not scan_nodes_ref:
            scan_nodes_ref = scans
        runs.append({
            "execution_time_ms": round(exec_ms, 3),
            "planning_time_ms": round(plan_ms, 3),
            "shared_hit_blocks": hit,
            "shared_read_blocks": read,
            "shared_buffers_total": hit + read,
            "scan_nodes": scans,
        })

    text_plan = run_psql(env, sql_input=explain_text_sql, args=["-A", "-t", "-q"]).strip()

    med_exec = round(float(statistics.median([r["execution_time_ms"] for r in runs])), 3)  # type: ignore[arg-type]
    med_plan = round(float(statistics.median([r["planning_time_ms"] for r in runs])), 3)  # type: ignore[arg-type]
    med_hit = int(statistics.median([r["shared_hit_blocks"] for r in runs]))  # type: ignore[arg-type]
    med_read = int(statistics.median([r["shared_read_blocks"] for r in runs]))  # type: ignore[arg-type]
    med_buf = int(statistics.median([r["shared_buffers_total"] for r in runs]))  # type: ignore[arg-type]

    return {
        "median_execution_time_ms": med_exec,
        "median_planning_time_ms": med_plan,
        "median_shared_hit_blocks": med_hit,
        "median_shared_read_blocks": med_read,
        "median_shared_buffers_total": med_buf,
        "scan_nodes": scan_nodes_ref,
        "runs": runs,
        "explain_text": text_plan,
    }


def render_markdown_report(
    results: list[dict[str, object]],
    generated_at: str,
) -> str:
    """Формує docs/optimization_report.md зі зведеною таблицею та планами До/Після."""
    lines: list[str] = [
        "# Звіт про оптимізацію продуктивності запитів (Фаза 8)",
        "",
        f"**Згенеровано:** `{generated_at}`  ",
        "**СКБД:** PostgreSQL 16 (`EXPLAIN (ANALYZE, BUFFERS)`, медіана з 3 вимірів після 1 warm-up прогону)  ",
        "**Методика:** Етап «До» — без 9 вторинних індексів + `VACUUM ANALYZE`; Етап «Після» — із 9 індексами з `sql/08_indexes_optimization.sql` + `VACUUM ANALYZE`.",
        "",
        "## Зведена таблиця порівняння «До / Після»",
        "",
        "| Запит | Основне сканування (До) | Основне сканування (Після) | Час До, мс | Час Після, мс | Прискорення | Буфери До | Буфери Після | Зменшення I/O |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]

    for item in results:
        code = item["code"]
        b = item["before"]
        a = item["after"]
        b_nodes = list(b["scan_nodes"])  # type: ignore[index]
        a_nodes = list(a["scan_nodes"])  # type: ignore[index]
        b_prior = [n for n in b_nodes if n.startswith("Seq Scan")] or b_nodes
        a_prior = [n for n in a_nodes if "idx_" in n] or [n for n in a_nodes if "Index" in n] or a_nodes
        b_scans = ", ".join(b_prior[:2]) if b_prior else "-"
        a_scans = ", ".join(a_prior[:2]) if a_prior else "-"
        lines.append(
            f"| **{code}** | `{b_scans}` | `{a_scans}` | "
            f"{b['median_execution_time_ms']:.3f} | {a['median_execution_time_ms']:.3f} | "  # type: ignore[index]
            f"**{item['speedup_x']:.2f}x** | "
            f"{b['median_shared_buffers_total']:,} | {a['median_shared_buffers_total']:,} | "  # type: ignore[index]
            f"**{item['buffer_reduction_pct']:.1f}%** |"
        )

    lines.extend(["", "## Детальні плани виконання `EXPLAIN (ANALYZE, BUFFERS)`", ""])

    for item in results:
        code = item["code"]
        b = item["before"]
        a = item["after"]
        lines.extend([
            f"### {code}: {item['purpose']}",
            "",
            f"- **Бізнес-правила:** {item['rules'] or '—'}",
            f"- **Прискорення:** `{item['speedup_x']:.2f}x` (`{b['median_execution_time_ms']:.3f} мс` → `{a['median_execution_time_ms']:.3f} мс`)",  # type: ignore[index]
            f"- **Зменшення буферів:** `{item['buffer_reduction_pct']:.1f}%` (`{b['median_shared_buffers_total']:,}` → `{a['median_shared_buffers_total']:,}` блоків)",  # type: ignore[index]
            "",
            "#### План ДО оптимізації",
            "```text",
            str(b["explain_text"]),  # type: ignore[index]
            "```",
            "",
            "#### План ПІСЛЯ оптимізації",
            "```text",
            str(a["explain_text"]),  # type: ignore[index]
            "```",
            "",
        ])

    return "\n".join(lines)


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    queries_path = root_dir / "sql" / "07_queries.sql"
    indexes_path = root_dir / "sql" / "08_indexes_optimization.sql"
    json_out = root_dir / "data" / "benchmark_results.json"
    md_out = root_dir / "docs" / "optimization_report.md"

    if not queries_path.exists():
        raise FileNotFoundError(f"Не знайдено {queries_path}")
    if not indexes_path.exists():
        raise FileNotFoundError(f"Не знайдено {indexes_path}")

    env = load_pg_env(root_dir)
    all_queries = parse_queries_file(queries_path)
    missing = [c for c in BENCHMARK_QUERY_CODES if c not in all_queries]
    if missing:
        raise RuntimeError(f"У {queries_path} відсутні бенчмарк-запити: {missing}")

    # -------------------------------------------------------------------------
    # ЕТАП «ДО»: видалення 9 вторинних індексів + VACUUM ANALYZE (autocommit)
    # -------------------------------------------------------------------------
    drop_sql = "\n".join(f"DROP INDEX IF EXISTS {idx};" for idx in SECONDARY_INDEXES)
    run_psql(env, sql_input=drop_sql)
    run_psql(env, args=["-c", "VACUUM ANALYZE;"])

    before_data: dict[str, dict[str, object]] = {}
    for code in BENCHMARK_QUERY_CODES:
        before_data[code] = measure_query(env, all_queries[code].sql)

    # -------------------------------------------------------------------------
    # ЕТАП «ПІСЛЯ»: накат 08_indexes_optimization.sql + VACUUM ANALYZE
    # -------------------------------------------------------------------------
    run_psql(env, args=["-f", str(indexes_path)])
    run_psql(env, args=["-c", "VACUUM ANALYZE;"])

    after_data: dict[str, dict[str, object]] = {}
    for code in BENCHMARK_QUERY_CODES:
        after_data[code] = measure_query(env, all_queries[code].sql)

    # Формування порівняльних метрик
    items: list[dict[str, object]] = []
    for code in BENCHMARK_QUERY_CODES:
        q = all_queries[code]
        b = before_data[code]
        a = after_data[code]
        b_exec = float(b["median_execution_time_ms"])  # type: ignore[arg-type]
        a_exec = float(a["median_execution_time_ms"])  # type: ignore[arg-type]
        b_buf = int(b["median_shared_buffers_total"])  # type: ignore[arg-type]
        a_buf = int(a["median_shared_buffers_total"])  # type: ignore[arg-type]

        speedup_x = round(b_exec / a_exec, 2) if a_exec > 0 else 0.0
        buf_red_pct = round(((b_buf - a_buf) / b_buf) * 100.0, 2) if b_buf > 0 else 0.0

        items.append({
            "code": code,
            "purpose": q.purpose,
            "rules": q.rules,
            "description": q.description,
            "before": b,
            "after": a,
            "speedup_x": speedup_x,
            "buffer_reduction_pct": buf_red_pct,
            "scan_types": {
                "before": b["scan_nodes"],
                "after": a["scan_nodes"],
            },
        })

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    payload = {
        "generated_at": generated_at,
        "queries": BENCHMARK_QUERY_CODES,
        "secondary_indexes": SECONDARY_INDEXES,
        "results": items,
    }

    json_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_out.write_text(render_markdown_report(items, generated_at), encoding="utf-8")

    print(f"Benchmark complete. Saved {json_out} and {md_out}")
    for it in items:
        b = it["before"]
        a = it["after"]
        print(
            f"  {it['code']}: {b['median_execution_time_ms']:.3f}ms -> {a['median_execution_time_ms']:.3f}ms "
            f"({it['speedup_x']:.2f}x), buffers {b['median_shared_buffers_total']} -> {a['median_shared_buffers_total']} "
            f"(-{it['buffer_reduction_pct']:.1f}%)"
        )


if __name__ == "__main__":
    main()
