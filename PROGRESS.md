# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин та після кожної пройденої фази разом із комітом і пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`.

## Checkpoint #4 — 2026-12-11 00:12 (Фази 8–9 реалізовано; триває фінальний звіт `tester`)
- **Активна фаза:** Завершення тестування Фаз 8–9 (`tester` `flash` прогнав `tests/test_phases_8_9.py` і `./scripts/run_full_pipeline.sh`).
- **Що завершено на цей момент:**
  - Фази 6–7 отримали **`VERDICT: APPROVE`** від `reviewer` (`pro`), внесено обидва P2-покращення (`04_triggers.sql`: скасування візиту на стоянці в ремонті; `05_functions_procedures.sql`: перевірка валюти тарифу в `sp_generate_invoice_for_contract`).
  - Фаза 8:
    - `sql/07_queries.sql`: **22 аналітичні `SELECT`-запити** (`Q01`–`Q22`, усі ≥2 таблиць, 7 підзапитів, CTE, віконні функції `RANK`/`DENSE_RANK`/`SUM OVER`/`LAG`), усі повертають непусті результати.
    - `sql/08_indexes_optimization.sql`: **9 вторинних індексів** (часткові покривні, складені покривні, FK-покривні, функціональний; разом 58 індексів у `pg_indexes`).
    - `scripts/benchmark_optimization.py` → `docs/optimization_report.md` та `data/benchmark_results.json`: реальне прискорення `Q03` **13.04×** (`−88.3%` I/O), `Q16` **6.35×** (`−55.2%`), `Q11` **2.91×** (`−93.2%`), `Q04` **2.01×** (`−74.5%`), `Q08` **1.40×** (`−42.9%`).
  - Фаза 9:
    - `scripts/capture_query_results.py` → `docs/query_results_snapshot.md` (знімок результатів усіх 22 запитів, 6 функцій, 4 представлень та rolled-back 5 процедур).
    - `scripts/run_full_pipeline.sh` — повне розгортання БД з нуля та прогін усіх 3 тест-сьютів однією командою.
- **Чому комітимо зараз:** 10-хвилинний чекпоінт (iteration 4); усі SQL/Python/Bash артефакти Фаз 8–9 та звіти бенчмарку вже готові й зберігаються в `origin main`.
- **Наступний крок:**
  1. Отримати фінальний `VERDICT: PASS` від `tester`, закомітити `tests/test_phases_8_9.py`, провести Staff-аудит `reviewer` (`pro`) для Фаз 8–9.
  2. Перейти до **Фази 10** (повна пояснювальна записка `docs/coursework_full.docx` за ДСТУ 3008:2015 + ДСТУ 8302:2015 + презентація захисту ≤10 слайдів та шпаргалка Q&A).
