#!/usr/bin/env bash
# =============================================================================
# Повний відтворюваний конвеєр розгортання та тестування БД (Фази 2–9)
# Виконує етапи без взаємного руйнування стану згідно з розділом 2.3 SPEC:
#   1) 01_schema + 02_roles -> test_phases_2_5.py
#   2) generate_seed_data + 03_import + 04_triggers + 05_funcs + 06_views + REFRESH MV -> test_phases_6_7.py
#   3) 08_indexes_optimization.sql (під postgres) + VACUUM ANALYZE
#   4) benchmark_optimization.py
#   5) capture_query_results.py -> test_phases_8_9.py (за наявності)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${ROOT_DIR}"

# Завантаження змінних із .env (або .env.example як fallback) без перезапису вже заданих у середовищі
load_env_defaults() {
    local env_file="$1"
    [[ -f "${env_file}" ]] || return 0
    while IFS='=' read -r key val; do
        key="${key%%[[:space:]]*}"
        [[ -z "${key}" || "${key}" == \#* ]] && continue
        val="${val#"${val%%[![:space:]]*}"}"
        val="${val%"${val##*[![:space:]]}"}"
        if [[ -z "${!key:-}" ]]; then
            export "${key}=${val}"
        fi
    done < "${env_file}"
}

load_env_defaults "${ROOT_DIR}/.env"
load_env_defaults "${ROOT_DIR}/.env.example"

export PGHOST="${PGHOST:-127.0.0.1}"
export PGPORT="${PGPORT:-${POSTGRES_PORT:-5433}}"
export PGDATABASE="${PGDATABASE:-${POSTGRES_DB:-airport_ground_handling}}"
export PGUSER="${PGUSER:-${POSTGRES_USER:-postgres}}"
export PGPASSWORD="${PGPASSWORD:-${POSTGRES_PASSWORD:-postgres_dev_password_change_me}}"
export DB_ROLE_DEV_PASSWORD="${DB_ROLE_DEV_PASSWORD:-coursework_role_dev_pwd}"

PIPELINE_START="$(date +%s)"

run_psql_file() {
    local sql_file="$1"
    psql -h "${PGHOST}" -p "${PGPORT}" -U "${PGUSER}" -d "${PGDATABASE}" -X -v ON_ERROR_STOP=1 -f "${sql_file}"
}

run_psql_cmd() {
    local sql_cmd="$1"
    psql -h "${PGHOST}" -p "${PGPORT}" -U "${PGUSER}" -d "${PGDATABASE}" -X -v ON_ERROR_STOP=1 -c "${sql_cmd}"
}

log_step() {
    echo ""
    echo "================================================================================"
    echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] $1"
    echo "================================================================================"
}

# 0. Перевірка доступності PostgreSQL
log_step "0. Перевірка доступності PostgreSQL (${PGHOST}:${PGPORT}/${PGDATABASE})"
if command -v pg_isready >/dev/null 2>&1; then
    pg_isready -h "${PGHOST}" -p "${PGPORT}" -U "${PGUSER}" -d "${PGDATABASE}"
fi
run_psql_cmd "SELECT version();" >/dev/null
echo "PostgreSQL готовий до роботи."

# 1. Фази 2–5: схема + ролі + тестування
T1="$(date +%s)"
log_step "1. Розгортання схеми (01_schema, 02_roles_and_grants) та тест Фаз 2–5"
run_psql_file "sql/01_schema.sql"
run_psql_file "sql/02_roles_and_grants.sql"
python3 tests/test_phases_2_5.py
echo "Крок 1 завершено за $(( $(date +%s) - T1 )) с."

# 2. Фази 6–7: генерація даних, імпорт, тригери, функції/процедури, представлення, тест Фаз 6–7
T2="$(date +%s)"
log_step "2. Генерація даних, імпорт (03), тригери (04), процедури (05), представлення (06) та тест Фаз 6–7"
python3 scripts/generate_seed_data.py
run_psql_file "sql/03_import_data.sql"
run_psql_file "sql/04_triggers.sql"
run_psql_file "sql/05_functions_procedures.sql"
run_psql_file "sql/06_views.sql"
run_psql_cmd "REFRESH MATERIALIZED VIEW mv_delay_analytics_summary;"
python3 tests/test_phases_6_7.py
echo "Крок 2 завершено за $(( $(date +%s) - T2 )) с."

# 3. Фаза 8: вторинні індекси оптимізації під власником postgres + VACUUM ANALYZE
T3="$(date +%s)"
log_step "3. Створення 9 вторинних індексів (08_indexes_optimization.sql) + VACUUM ANALYZE"
run_psql_file "sql/08_indexes_optimization.sql"
run_psql_cmd "VACUUM ANALYZE;"
echo "Крок 3 завершено за $(( $(date +%s) - T3 )) с."

# 4. Фаза 8: бенчмарк EXPLAIN (ANALYZE, BUFFERS) «До» і «Після»
T4="$(date +%s)"
log_step "4. Бенчмарк оптимізації запитів (scripts/benchmark_optimization.py)"
python3 scripts/benchmark_optimization.py
echo "Крок 4 завершено за $(( $(date +%s) - T4 )) с."

# 5. Фаза 9: знімок результатів запитів/функцій/представлень/процедур + тест Фаз 8–9
T5="$(date +%s)"
log_step "5. Знімок результатів (scripts/capture_query_results.py) та перевірка Фаз 8–9"
python3 scripts/capture_query_results.py
if [[ -f "tests/test_phases_8_9.py" ]]; then
    python3 tests/test_phases_8_9.py
else
    echo "Примітка: tests/test_phases_8_9.py ще не створено — крок тестування пропущено."
fi
echo "Крок 5 завершено за $(( $(date +%s) - T5 )) с."

# 6. Підсумковий контроль стану БД
log_step "6. Підсумковий стан БД після завершення конвеєра"
run_psql_cmd "
SELECT
    (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE') AS tables_cnt,
    (SELECT COUNT(*) FROM pg_indexes WHERE schemaname = 'public') AS indexes_cnt,
    (SELECT COUNT(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND NOT t.tgisinternal) AS triggers_cnt,
    (SELECT COUNT(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public' AND p.prokind IN ('f','p') AND p.proname NOT LIKE 'fn_trg_%') AS routines_cnt,
    (SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind IN ('v','m')) AS views_cnt,
    (SELECT COUNT(*) FROM flight_turnaround) AS turnarounds_cnt;
"

TOTAL_ELAPSED="$(( $(date +%s) - PIPELINE_START ))"
echo ""
echo "Увесь конвеєр (Фази 2–9) успішно завершено за ${TOTAL_ELAPSED} с."
