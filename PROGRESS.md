# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин та після кожної пройденої фази разом із комітом і пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`.

## Checkpoint #5 — 2026-12-11 00:18 (Фази 8–9 ЗАВЕРШЕНО та APPROVE; активна Фаза 10)
- **Активна фаза:** Фаза 10 (Повна пояснювальна записка `docs/coursework_full.docx` за ДСТУ 3008:2015 / ДСТУ 8302:2015 + презентація захисту ≤ 10 слайдів + шпаргалка Q&A).
- **Що завершено й схвалено (Фази 8–9 — `tester`: 49/49 PASS, `reviewer`: `VERDICT: APPROVE`):**
  - Виправлено `P0`-баг у `fn_equipment_utilization_rate` (`FILTER (WHERE ea.id IS NOT NULL)` — усунуто хибні `336.00` год / `100.00%` для 6 неробочих одиниць техніки), додано регресійний тест у `tests/test_phases_8_9.py` (7/7 PASS; сумарно 29 + 13 + 7 = **49/49 PASS**).
  - Внесено P2-уточнення (`Q07` коментар `у HAVING`, безумовний запуск `test_phases_8_9.py` у `run_full_pipeline.sh`), перегенеровано `docs/query_results_snapshot.md`.
  - Уся БД-частина курсової роботи (**Фази 2–9**) повністю завершена, протестована та схвалена.
- **Що відбувається зараз (і чому):**
  - За `SPEC` Фази 10 від `architect` (`pro`) паралельно працюють 3 `writer` (`flash`):
    1. `docs/00_intro_and_analogs.md`, `docs/05_implementation_and_roles.md`, `docs/07_conclusions_and_refs.md` + `[1]`–`[3]` у `docs/02_domain_description.md`;
    2. `docs/06_sql_work_and_optimization.md` (Розділ 7);
    3. `presentation/defense_slides.md`, `presentation/qa_cheatsheet.md`, `scripts/build_pptx.py` → `presentation/defense_presentation.pptx`, `scripts/build_full_docx.py`.
- **Наступний крок:** зібрати `docs/coursework_full.docx`, прогнати `tester` (автоаудит ДСТУ + презентації + регресія) та фінальний `reviewer` (`pro`), зробити фінальний коміт і push.
