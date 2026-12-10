# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин разом із комітом та пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`, щоб у разі обриву сесії або ліміту будь-який агент міг миттєво відновити контекст.

## Checkpoint #1 — 2026-12-10 23:42 (Фази 2–5: SPEC + Реляційна модель + Docker PostgreSQL 16)
- **Активна фаза:** Завершення реалізації Фаз 2–5 (`Writer-SQL` закінчує перевірку `sql/01_schema.sql` та `sql/02_roles_and_grants.sql`).
- **Що завершено на цей момент:**
  - `architect` (`pro`): спроєктовано повний `SPEC` Фаз 2–5 (24 таблиці в `snake_case`, 30 FK з політиками `RESTRICT`/`CASCADE`, 25 послідовностей, `EXCLUDE USING gist`, `GENERATED ALWAYS AS ... STORED`, 5 системних ролей із column-level `UPDATE`).
  - `writer` (`flash`, Docs): створено і перевірено `docs/04_relational_model.md` (Розділ 4 за ДСТУ 3008:2015, Таблиці 4.1–4.26, 0 бектиків, 0 довгих тире, 30/30 FK, 18/18 БП).
  - `writer` (`flash`, SQL & Infra): піднято контейнер `airport_gh_postgres` (PostgreSQL 16 на порту `5433`, статус `healthy`), триває фінальна перевірка `sql/01_schema.sql` і `sql/02_roles_and_grants.sql`.
- **Чому саме так:** розбили реалізацію на 2 паралельних `writer`-а на неперетинних файлах; комітимо зараз завершений `docs/04_relational_model.md`, а `sql/*` і `docker-compose.yml` закомітимо одразу після рапорту `Writer-SQL` та перевірки `tester` (`flash`).
- **Наступний крок:**
  1. Дочекатися фінального звіту `Writer-SQL` і закомітити `docker-compose.yml`, `.env.example`, `sql/01_schema.sql`, `sql/02_roles_and_grants.sql`.
  2. Запустити `tester` (`flash`) для повної незалежної верифікації Фаз 2–5 (24 таблиці, 30 FK, 25 sequences, позитивні/негативні `CHECK`/`EXCLUDE`, 5 ролей через `SET ROLE`).
  3. Запустити `reviewer` (`pro`) для Staff-аудиту Фаз 2–5, після чого перейти до **Фази 6 (Генератор і імпорт CSV-даних)** та **Фази 7 (Тригери, процедури, функції, представлення)**.
