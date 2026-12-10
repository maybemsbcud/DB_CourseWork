# Журнал прогресу курсової роботи (Checkpoint Log)

## FINAL — 2026-12-11 00:27 (УСІ ФАЗИ 0–10 ЗАВЕРШЕНО, ПРОТЕСТОВАНО ТА СХВАЛЕНО!)
- **Статус проєкту:** ✅ **COMPLETE — готово до здачі та захисту**
- **Результати автоматизованого тестування (`54/54 PASS`, `0 failed`, `0 skipped`):**
  - `tests/test_phases_2_5.py`: **29/29 PASS** (PostgreSQL 16 Docker, `btree_gist`, 24 таблиці, 30 FK, 25 послідовностей, 5 `EXCLUDE USING gist`, `GENERATED ALWAYS`, 5 системних ролей).
  - `tests/test_phases_6_7.py`: **13/13 PASS** (126 534 рядки, обидва порядки `03→04` та `04→03`, 9 тригерів, 6 функцій, 5 процедур, 4 представлення, ізоляція ролей).
  - `tests/test_phases_8_9.py`: **7/7 PASS** (P0/P2 регресія, 22 аналітичні запити `Q01`–`Q22`, 9 вторинних індексів, чесний `EXPLAIN (ANALYZE, BUFFERS)` бенчмарк `1.41x–13.35x`, знімок результатів).
  - `tests/test_phase_10_docs.py`: **5/5 PASS** (повний ДСТУ-аудит `docs/coursework_full.docx`, аудит 10-слайдової `presentation/defense_presentation.pptx`, перевірка 5 живих SQL-правок із `presentation/qa_cheatsheet.md` на живому PostgreSQL 16).
- **Staff Code Review (`reviewer` `pro`):** **`VERDICT: APPROVE`** на всі фази (2–5, 6–7, 8–9, 10) + застосовано фінальні P2-полірування (`pg_sequences` у Розділі 5, підводка `7.2`, роль `billing_manager` у питанні #14 `qa_cheatsheet.md`).
- **Локальні бінарні артефакти (не комітяться в Git згідно з `.gitignore`, перезбираються однією командою):**
  - `docs/coursework_part1.docx` (Частина 1: титулка + Розд. 1.1 + Розд. 3)
  - `docs/coursework_full.docx` (Повна пояснювальна записка за ДСТУ 3008:2015 / ДСТУ 8302:2015 + Додатки А–В, ~2.08 МБ)
  - `presentation/defense_presentation.pptx` (10 слайдів, 16:9, діаграми + таблиця бенчмарку + Speaker Notes 4 хв 20 с, ~1.89 МБ)
- **Ручні кроки студента перед друком / захистом:**
  1. Відкрити `docs/coursework_full.docx` у Word/LibreOffice, дозволити оновлення полів (`ЗМІСТ` — права кнопка → Оновити поле), вписати своє по батькові та ПІБ/посаду керівника на титульній сторінці й листі завдання.
  2. Переглянути `presentation/defense_presentation.pptx` і `presentation/qa_cheatsheet.md` перед виступом.
