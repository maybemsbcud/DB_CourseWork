# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин та після кожної пройденої фази разом із комітом і пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`.

## Checkpoint #6 — 2026-12-11 00:22 (Фаза 10 зібрана: повна записка `coursework_full.docx` + 10-слайдова презентація + Q&A; триває фінальна верифікація)
- **Активна фаза:** Фінальне тестування (`tester` `flash` — `tests/test_phase_10_docs.py`) та Staff-аудит (`reviewer` `pro`) Фази 10.
- **Що завершено на цей момент:**
  - Уся БД-частина (Фази 2–9): **49/49 автотестів PASS**, `reviewer`: `VERDICT: APPROVE`.
  - Текстові розділи записки за ДСТУ 3008:2015 / ДСТУ 8302:2015 (0 порушень):
    - `docs/00_intro_and_analogs.md` (Вступ, 1.2 Аналіз `INFORM GroundStar` / `SITA Airport Management` / `Amadeus AODB`, Висновки 1, Розділ 2);
    - `docs/02_domain_description.md` (точковий патч `[1]`–`[3]`);
    - `docs/05_implementation_and_roles.md` (Розділ 5 із `db_schema.png` і 126 534 рядками + Розділ 6 по 5 ролях);
    - `docs/06_sql_work_and_optimization.md` (Розділ 7: 22 запити, 11 функцій/процедур, 9 тригерів, 4 представлення, 9 індексів + `EXPLAIN ANALYZE`, 49/49 тестів);
    - `docs/07_conclusions_and_refs.md` (Загальні висновки + 12 реальних джерел `[1]`–`[12]`, 0 висячих посилань).
  - Повна пояснювальна записка: `scripts/build_full_docx.py` → `docs/coursework_full.docx` (**2.08 МБ**, 835 абзаців, 85 таблиць, Додатки А, Б, В, вбудований аудит ДСТУ: **PASS**).
  - Матеріали захисту: `presentation/defense_slides.md` (10 слайдів, 4 хв 20 с), `presentation/qa_cheatsheet.md` (14 питань + 5 перевірених на БД живих SQL-правок), `scripts/build_pptx.py` → `presentation/defense_presentation.pptx` (1.89 МБ, 10 слайдів, вбудовані діаграми та Speaker Notes).
- **Наступний крок:** отримати `PASS` від `tester` по Фазі 10 та `APPROVE` від `reviewer` (`pro`), вимкнути 10-хвилинний таймер і передати готовий результат студенту.
