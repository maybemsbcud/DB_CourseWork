# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин та після кожної пройденої фази разом із комітом і пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`.

## Checkpoint #3 — 2026-12-11 00:02 (Фази 6–7 протестовано: 13/13 PASS; триває Reviewer audit)
- **Активна фаза:** Staff Code Review (`reviewer` `pro`) Фаз 6–7; підготовка переходу до Фази 8 (20+ SELECT-запитів та індексна оптимізація `EXPLAIN ANALYZE`).
- **Що завершено й протестовано (`tester`: 13/13 PASS):**
  - Фаза 6:
    - `scripts/generate_seed_data.py` — детермінований генератор (`seed=2026`, 1.2 с) **126 534 рядків** у 24 таблицях (`flight_turnaround=6000`, `service_order=30798`, `crew_assignment=39595`, `equipment_assignment=23943`, `invoice=398`, `invoice_line=22988`), 0 конфліктів, 0 порушень `БП-1`–`БП-18`.
    - `data/sample_import_data.csv` — 50 рядків `flight_turnaround` для Додатку В.
    - `sql/03_import_data.sql` — ідемпотентний `\copy`-імпорт за ~6 с із синхронізацією всіх 25 sequences; підтверджено обидва порядки накатування (`03 → 04` та `04 → 03`).
    - `scripts/generate_db_schema_diagram.py` + `diagrams/db_schema.svg` + `diagrams/db_schema.png` (3200 px, згенеровано з живого каталогу PostgreSQL).
  - Фаза 7:
    - `sql/04_triggers.sql` — **9 тригерів** на основі 8 `SECURITY DEFINER` функцій (`БП-3,5,6,7,8,10,12,14,15,16,17,18`).
    - `sql/05_functions_procedures.sql` — **11 об’єктів** (6 функцій + 5 процедур) з ізольованими правами `GRANT EXECUTE`.
    - `sql/06_views.sql` — **4 представлення** (3 `VIEW` + 1 `MATERIALIZED VIEW` `mv_delay_analytics_summary`) з рольовими `GRANT SELECT`.
    - `tests/test_phases_6_7.py` — **13/13 інтеграційних тестів PASS** (включно з наскрізним бізнес-сценарієм та рольовими перевірками `SET LOCAL ROLE`).
- **Чому комітимо зараз:** минуло 10 хв після попереднього коміту `b55823f`; зберігаємо повністю протестовані артефакти Фаз 6–7 у `origin main`, поки `reviewer` (`pro`) виконує Staff-аудит.
- **Наступний крок:**
  1. Отримати `VERDICT: APPROVE` від `reviewer` (`pro`) (або виправити знахідки `P0`/`P1`, якщо будуть).
  2. Перейти до **Фази 8** (`architect` → `writer` → `tester` → `reviewer`): ≥20 `SELECT`-запитів (`sql/07_queries.sql`) + індекси й заміри `EXPLAIN (ANALYZE, BUFFERS)` до/після (`sql/08_indexes_optimization.sql`).
  3. **Фаза 9** (зведений тест-раннер) і **Фаза 10** (повна пояснювальна записка `docs/coursework_full.docx` за ДСТУ 3008:2015 + презентація захисту ≤10 слайдів).
