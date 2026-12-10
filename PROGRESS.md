# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин та після кожної пройденої фази разом із комітом і пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`.

## Checkpoint #2 — 2026-12-10 23:50 (Фази 2–5 ЗАВЕРШЕНО та APPROVE; старт Фаз 6–7)
- **Активна фаза:** Фаза 6 (Генератор і імпорт CSV-даних) + Фаза 7 (Тригери, процедури/функції, представлення).
- **Що завершено й провалідовано (Фази 2–5 — `VERDICT: PASS` + `VERDICT: APPROVE`):**
  - Фаза 2: `.env.example`, `docker-compose.yml` — контейнер `airport_gh_postgres` (`PostgreSQL 16.16`, `btree_gist 1.7`, порт `5433`, UTC, `healthy`).
  - Фаза 3: `docs/04_relational_model.md` — Розділ 4 за ДСТУ 3008:2015 (Таблиці 4.1–4.26, 24 таблиці, 30 FK, 18 БП, 3НФ; застосовано P2-уточнення від `reviewer` про `pg_sequences` і `bpchar`).
  - Фаза 4: `sql/01_schema.sql` — ідемпотентний DDL (24 таблиці, 30 FK, 25 послідовностей: 23 identity + `seq_contract_number` + `seq_invoice_number`, 5 `EXCLUDE USING gist`, `invoice_line.line_amount GENERATED ALWAYS AS ... STORED`). *(Примітка: `diagrams/db_schema.png` буде автозгенеровано з каталогу PostgreSQL).*
  - Фаза 5: `sql/02_roles_and_grants.sql` — 5 системних ролей (`db_admin`, `handling_dispatcher`, `ramp_supervisor`, `billing_manager`, `analytics_viewer`), повний lockdown `PUBLIC`, column-level `UPDATE`, 1-в-1 до Таблиці 3.3.
  - Тести: `tests/test_phases_2_5.py` — **29/29 тестів PASS** на живому PostgreSQL 16.
  - Рев’ю: `reviewer` (`pro`) повернув **`VERDICT: APPROVE`** (0 P0, 0 P1).
- **Що відбувається зараз (і чому):**
  - Запущено `architect` (`pro`) для проєктування детального `SPEC` **Фаз 6 і 7**:
    - Фаза 6: детермінований Python-генератор реалістичних авіаційних даних (`scripts/generate_seed_data.py`) на 5 000+ візитів і 30 000+ нарядів (для справжньої оптимізації в Фазі 8) + `sql/03_import_data.sql` (`\copy` із явними стовпцями без `line_amount` і синхронізацією всіх 25 sequences) + компактний `data/sample_import_data.csv` для Додатку + скрипт генерації фізичної діаграми `diagrams/db_schema.png` із каталогу PostgreSQL.
    - Фаза 7: 7 тригерів (`sql/04_triggers.sql` з `SECURITY DEFINER` і `SET search_path = public, pg_temp`), 11 збережених процедур та функцій (`sql/05_functions_procedures.sql`), 4–5 представлень (`sql/06_views.sql`) + права ролей на представлення та функції.
- **Наступний крок:** після отримання `SPEC` Фаз 6–7 запустити `writer` (`flash`) → `tester` (`flash`) → `reviewer` (`pro`), далі перейти до Фаз 8–9 (20+ запитів, `EXPLAIN ANALYZE` оптимізація, повні автотести) та Фази 10 (повна записка + презентація).
