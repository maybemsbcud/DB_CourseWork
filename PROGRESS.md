# Журнал прогресу курсової роботи (Checkpoint Log)

## PHASE 11 — 2026-12-11 12:48 (Правки за відгуком керівника, суворий ДСТУ 3008:2015, скорочення обсягу — APPROVED)
- **Статус проєкту:** ✅ **COMPLETE — схвалено (`VERDICT: APPROVE`), `55/55 PASS`**
- **Що виконано у Фазі 11:**
  - **Нове бізнес-правило `БП-19`:** формалізовано узгодження `InvoiceLine.TariffId` із `ServiceOrder.ServiceTypeId`, `AircraftType.WingspanCategory`, `Invoice.Currency` та періодом дії тарифу `ValidFrom..ValidTo`; реалізовано 4 перевірки `[БП-19]` у `fn_trg_validate_invoice_line()` (`sql/04_triggers.sql`) та 4 негативні автотести в `tests/test_phases_6_7.py`; синхронізовано всі документи (`19 бізнес-правил`), `coursework_part1.docx`, `coursework_full.docx` і презентацію.
  - **Бекапи перед правками:** `docs/backup/coursework_full_before_phase11.docx` та `docs/backup/coursework_part1_before_phase11.docx` (додано `docs/backup/` до `.gitignore`).
  - **Суворий ДСТУ 3008:2015 без кольору та ШІ-маркерів:** у `docs/coursework_full.docx` та `docs/coursework_part1.docx` гарантовано `0 <w:shd>` (усі таблиці й блоки коду білі без заливки), `0` нечорних кольорів у `document.xml`/`header*.xml`/`styles.xml`, `0` жирного тексту в усіх клітинках таблиць, абзацах, списках і коді (лише заголовки та офіційні штампи титулки/листа завдання), `0` довгих тире `—`, `0` `` ` `` та `**` по всьому репозиторію.
  - **Скорочення обсягу `coursework_full.docx` під скриншоти:** абзаців `835 -> 616`, таблиць `85 -> 59` (у Додатку Б громіздкі 30+ таблиць результатів і сирі дампи `EXPLAIN` замінено на компактні зведені `Таблиця Б.1` / `Таблиця Б.2` і 6 чистих рамок-слотів `Рисунок Б.1` – `Рисунок Б.6` для вставки скриншотів студентом; у Розділі 7.1 залишено всі 22 описи та 7 репрезентативних SQL-блоків із посиланням на Додаток А.7).
- **Результати автоматизованого тестування (`55/55 PASS`, `0 failed`, `0 skipped`):**
  - `tests/test_phases_2_5.py`: **29/29 PASS**
  - `tests/test_phases_6_7.py`: **13/13 PASS** (у т.ч. 4 нові негативні тести `[БП-19]`)
  - `tests/test_phases_8_9.py`: **7/7 PASS** (`EXPLAIN (ANALYZE, BUFFERS)` `1.62x–12.55x`, `Q03 = 12.55x`, буфери `-88.3%`)
  - `tests/test_phase_10_docs.py`: **6/6 PASS** (суворий XML-аудит безколірності, жирного шрифту, `БП-19`, збігу `Таблиці 7.5` і `Таблиці Б.2` з `idx_*`, презентації та 5 живих SQL-сценаріїв).
- **Staff Code Review (`reviewer` `pro`, Iteration 2):** **`VERDICT: APPROVE`** (`P0 = 0`, `P1 = 0`).

## FINAL (Phases 0–10) – 2026-12-11 00:27 (УСІ ФАЗИ 0–10 ЗАВЕРШЕНО)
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
