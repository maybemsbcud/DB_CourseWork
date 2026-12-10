# Журнал прогресу курсової роботи (Checkpoint Log)

> Цей файл оновлюється кожні ~10 хвилин разом із комітом та пушем у `git@github-old:maybemsbcud/DB_CourseWork.git`, щоб у разі обриву сесії або ліміту будь-який агент міг миттєво відновити контекст.

## Поточний статус
- **Активна фаза:** Фаза 2 (Середовище PostgreSQL + Git) → Фаза 3 (Реляційна модель 24 таблиць)
- **Стан конвеєра агентів (`dev-pipeline`):** ініціалізовано оркестратор + запуск `architect` (`pro`) для проєктування `SPEC` Фаз 2–4.
- **Що виконано:**
  - Фаза 0–1 (Частина 1): предметне середовище, 24 сутності, 30 зв’язків, 18 БП, 5 ролей, ER-діаграма Crow’s Foot, `coursework_part1.docx` (пройшло аудит).
  - Перенесено проєкт у `/home/vasia/projects/coursework`, створено `MASTER_PLAN.md`, `README.md`, `.gitignore`.
  - Ініціалізовано Git-репозиторій та підключено remote `origin` (`git@github-old:maybemsbcud/DB_CourseWork.git`).
- **Наступний крок:**
  1. Отримати `SPEC` від `architect` (`pro`) для Docker PostgreSQL 16, реляційної моделі (`docs/04_relational_model.md`) та DDL (`sql/01_schema.sql`).
  2. Делегувати `writer` (`flash`) реалізацію `docker-compose.yml`, `docs/04_relational_model.md`, `sql/01_schema.sql`.
  3. Прогнати верифікацію через `tester` (`flash`) і рев’ю через `reviewer` (`pro`).
