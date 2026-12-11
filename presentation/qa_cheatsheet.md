# Шпаргалка до захисту: 15 питань комісії та 5 сценаріїв «живих правок» SQL

---

## Частина 1. 15 типових питань комісії та чіткі відповіді

### 1. Чому в БД є одночасно таблиця `role`/`employee_role` і системні ролі PostgreSQL (`handling_dispatcher`, `billing_manager` тощо)? Чи не дублювання це?
**Як відповідати вголос:**  
Ні, це різні рівні безпеки. Таблиці `role` та `employee_role` моделюють *прикладну предметну область* (штатні виробничі допуски конкретного працівника: хто має право підписати акт огляду GSE або сформувати наряд – `БП-7`). Натомість `db_admin`, `handling_dispatcher`, `ramp_supervisor`, `billing_manager` і `analytics_viewer` – це *системні ролі СКБД* (`CREATE ROLE` + `GRANT`), які ізолюють підключення клієнтських застосунків до таблиць, функцій і представлень.

### 2. Чи не порушують `invoice.total_amount`, `invoice_line.line_amount` і `invoice_line.applied_unit_price` третю нормальну форму (3НФ)?
**Як відповідати вголос:**  
- `applied_unit_price` – це не транзитивна залежність, а обов’язковий *історичний фінансовий знімок* тарифу на дату надання послуги (`БП-17`): якщо через пів року тариф у `service_tariff` зміниться, суми минулих виставлених рахунків не мають перераховуватись.
- `line_amount` оголошено як `GENERATED ALWAYS AS (quantity * applied_unit_price) STORED`, тобто СКБД гарантує неможливість розбіжності всередині рядка.
- `invoice.total_amount` – це усвідомлена *контрольована денормалізація* для миттєвої видачі балансу рахунків (`БП-16`), захищена трьома рівнями:
  1. колонкові привілеї `GRANT INSERT (...)` та `GRANT UPDATE (...)` на `invoice` для `billing_manager` без стовпця `total_amount`;
  2. блокування ручної зміни (`pg_trigger_depth() <= 1`) або ненульової початкової вставки поза системною роллю `postgres` у рядковому тригері `trg_validate_invoice_contract`, тоді як автоматичний перерахунок виконує `trg_recalc_invoice_total` при `INSERT/UPDATE/DELETE` на `invoice_line`;
  3. фінальний операторний тригер `trg_verify_invoice_totals_stmt` (`AFTER INSERT OR UPDATE OR DELETE ON invoice_line FOR EACH STATEMENT`), що перевіряє інваріант `invoice.total_amount = COALESCE(SUM(line_amount), 0.00)`.

### 3. Як працює `EXCLUDE USING gist` і навіщо потрібне розширення `btree_gist`?
**Як відповідати вголос:**  
Звичайний `UNIQUE` перевіряє лише рівність значень, але не перетин часових інтервалів. Розширення `btree_gist` дозволяє поєднувати в одному GiST-індексі скалярний оператор рівності (`=`, наприклад `stand_id WITH =`) та оператор перетину діапазонів (`&&`, наприклад `tstzrange(started_at, finished_at, '[)') WITH &&`). У нас так реалізовано 5 декларативних обмежень (`БП-2`, `БП-4`, `БП-9`, `БП-11`, `БП-13`), і жодна гонка транзакцій не зможе створити подвійне бронювання стоянки, техніки чи працівника.

### 4. Чому тригерні функції та `fn_get_expiring_permits_and_inspections` оголошено з `SECURITY DEFINER SET search_path = public, pg_temp`?
**Як відповідати вголос:**  
За матрицею найменших привілеїв (Таблиця 3.3) бригадир (`ramp_supervisor`) не має `SELECT` на `airline` і `handling_contract` (а також на `invoice`/`invoice_line`), менеджер білінгу (`billing_manager`) не має `SELECT` на `equipment_inspection`, а диспетчер (`handling_dispatcher`) не має доступу до `invoice` та `invoice_line`. Якщо тригер працює як `SECURITY INVOKER`, він впаде з `permission denied` під час міжтабличних перевірок (наприклад, при зміні `service_order` тригер перевіряє відсутність позиції в `invoice_line`, куди диспетчер і бригадир не мають доступу), а тригер перерахунку не зміг би оновити `invoice.total_amount`, захищений колонковими правами від `billing_manager`. `SECURITY DEFINER` забезпечує підхід *defense-in-depth* і безпечний перерахунок `invoice.total_amount` від імені власника, а `SET search_path = public, pg_temp` захищає від підміни об’єктів через іншу схему.

### 5. Чому для рядкових кодів (`iata_code`, `wingspan_category`, `status`) використано `VARCHAR(N)` + `CHECK`, а не `CHAR(N)` або `ENUM`?
**Як відповідати вголос:**  
`CHAR(N)` доповнює значення пробілами, що ускладнює порівняння та формування рядків у драйверах, а в PostgreSQL `VARCHAR(N)` не має накладних витрат за швидкістю порівняно з `TEXT`. Замість `ENUM` використано `VARCHAR` + іменований `CHECK (... IN (...))`, тому що додавання нового статусу чи категорії через `ALTER TABLE ... DROP/ADD CONSTRAINT` простіше й гнучкіше в міграціях, ніж модифікація типу `ENUM`.

### 6. Навіщо перед кожним етапом бенчмарку («До» і «Після») виконується `VACUUM ANALYZE;`?
**Як відповідати вголос:**  
Після масового `TRUNCATE` та `\copy` у таблиці ще не оновлені статистика планувальника (`pg_statistic`) та мапа видимості сторінок (*Visibility Map*). Без `VACUUM ANALYZE` PostgreSQL або недооцінить селективність, або під час `Index Only Scan` усе одно звертатиметься до heap-сторінок (`Heap Fetches > 0`). Після `VACUUM ANALYZE` індексні запити на `Q08`, `Q11`, `Q16` виконують чистий `Index Only Scan` із мінімальним числом буферів (`Heap Fetches: 0`).

### 7. Як реалізовано column-level права для `ramp_supervisor` і навіщо це потрібно?
**Як відповідати вголос:**  
Бригадир перону (`ramp_supervisor`) не повинен змінювати інвентарний номер чи модель спецтехніки в таблиці `equipment`, але може оперативно перевести одиницю техніки в несправний стан (`UnderRepair`). Тому для нього видано точковий привілей `GRANT UPDATE (status) ON equipment TO ramp_supervisor;` замість повного `GRANT UPDATE ON equipment`.

### 8. Чому `analytics_viewer` не має доступу до таблиць `employee`, `role`, `employee_role` і функції `fn_get_expiring_permits_and_inspections`?
**Як відповідати вголос:**  
Це захист персональних даних персоналу (ПІБ, телефони, табельні номери, дисциплінарні/кадрові статуси `Suspended`/`Dismissed`). Аналітик отримує знеособлену операційну та фінансову статистику через `vw_active_turnaround_board`, `vw_gse_compliance_status`, `vw_airline_billing_summary` та `mv_delay_analytics_summary`, де жодних персональних полів працівників немає.

### 9. Чому для `invoice_line` вибрано `ON DELETE CASCADE` від `invoice`, але `ON DELETE RESTRICT` від `service_order` і `service_tariff`?
**Як відповідати вголос:**  
Позиції рахунку (`invoice_line`) не існують окремо від самого рахунку (`invoice`), тому при видаленні чернетки рахунку її рядки мають видалятися каскадно (`CASCADE`). Натомість не можна допустити видалення виконаного наряду або історичного тарифу, якщо на них уже посилається виставлений рахунок, тому там встановлено `ON DELETE RESTRICT`.

### 10. Чому деякі правила реалізовано через `CHECK`/`EXCLUDE`, а інші (`БП-3`, `БП-6`, `БП-8`, `БП-10`, `БП-17`, `БП-18`, `БП-19`) – тригерами?
**Як відповідати вголос:**  
`CHECK` та `EXCLUDE` працюють виключно в межах одного рядка або індексу однієї таблиці й не можуть робити `JOIN` до іншої таблиці. Перевірки, які потребують читання сусідніх таблиць (наприклад, порівняння `aircraft_type.wingspan_category` зі `stand.max_wingspan_category` у `БП-3`, сумісності допуску бригади й техніки у `БП-8` або перевірка 4 вимірів тарифу позиції рахунку у `БП-19`), винесено в `BEFORE`-тригери.

### 11. Чому перевірка `БП-8` (сумісність допуску працівника та вимог спецтехніки) стоїть одразу в двох тригерах?
**Як відповідати вголос:**  
У реальній роботі диспетчер або процедура може спочатку призначити бригаду (`crew_assignment`), а потім техніку (`equipment_assignment`), або навпаки. Якби перевірка була лише в одному тригері, порушення при зворотному порядку вставки залишилося б непоміченим. Симетрична перевірка в обох тригерах усуває цю вразливість.

### 12. У чому різниця між звичайним `VIEW` та `MATERIALIZED VIEW` (`mv_delay_analytics_summary`)?
**Як відповідати вголос:**  
Звичайне `VIEW` (`vw_active_turnaround_board`, `vw_gse_compliance_status`, `vw_airline_billing_summary`) щоразу виконує базовий `SELECT` і показує дані в реальному часі (що критично для табло рейсів і білінгу). `MATERIALIZED VIEW` фізично зберігає вже агрегований 5-табличний зріз затримок для швидких аналітичних звітів і оновлюється за регламентом командою `REFRESH MATERIALIZED VIEW mv_delay_analytics_summary;`.

### 13. Навіщо в індексах Фази 8 використано `INCLUDE (...)` та часткові умови `WHERE status IN (...)`?
**Як відповідати вголос:**  
- Умова `WHERE status IN ('Planned', 'Assigned', 'InProgress')` у `idx_service_order_active_turnaround` зменшує розмір індексу в ~9 разів (відсікає 27 тисяч історичних нарядів), роблячи оперативний пошук миттєвим.
- Конструкція `INCLUDE (...)` додає неключові стовпці на листяний рівень B-Tree без ускладнення сортування дерева, завдяки чому PostgreSQL виконує `Index Only Scan` без звернення до таблиці.

### 14. Що станеться, якщо одночасно два менеджери з білінгу (`billing_manager`) запустять `sp_generate_invoice_for_contract` для одного договору?
**Як відповідати вголос:**  
Усі вставки позицій `invoice_line` захищено унікальним обмеженням `uq_invoice_line_service_order UNIQUE (service_order_id)` (`БП-17`). Перша транзакція успішно сформує рахунок, а друга отримає помилку унікальності й відкотиться, не допустивши подвійного білінгу одного наряду.

### 15. Як реалізовано бізнес-правило `БП-19` і чому недостатньо лише зовнішнього ключа `tariff_id`?
**Як відповідати вголос:**  
Зовнішній ключ `fk_invoice_line_tariff` гарантує лише існування запису в `service_tariff`, але не заважає помилково підставити тариф від іншої послуги, іншої категорії розмаху крил (`A–F`), у чужій валюті або за застарілою версією прайсу. Тому в тригері `trg_validate_invoice_line` (`fn_trg_validate_invoice_line()`) реалізовано перевірку `[БП-19]` за чотирма вимірами: збіг `service_type_id` із нарядом, збіг `wingspan_category` з типом ПС, збіг `currency` із рахунком та належність дати завершення наряду до `[valid_from, COALESCE(valid_to, '9999-12-31')]`.

---

## Частина 2. 5 сценаріїв «внести зміну в код на льоту» (`BEGIN; ... ROLLBACK;`)

Усі команди виконуються в `psql -h 127.0.0.1 -p 5433 -U postgres -d airport_ground_handling` без збереження тестових змін у БД (після перевірки відкочуються `ROLLBACK;`).

### Сценарій 1. Додати стовпець пріоритету та `CHECK`-обмеження до `service_order`
```sql
BEGIN;
ALTER TABLE service_order
    ADD COLUMN priority SMALLINT NOT NULL DEFAULT 3,
    ADD CONSTRAINT chk_service_order_priority CHECK (priority BETWEEN 1 AND 5);

SELECT id, status, priority FROM service_order LIMIT 5;
ROLLBACK;
```

### Сценарій 2. Створити нове оперативне представлення завантаженості авіакомпаній і видати права `analytics_viewer`
```sql
BEGIN;
CREATE OR REPLACE VIEW vw_airline_turnaround_summary AS
SELECT
    al.iata_code,
    al.name AS airline_name,
    COUNT(ft.id) AS total_turnarounds,
    COUNT(*) FILTER (WHERE ft.status = 'Cancelled') AS cancelled_count
FROM airline al
LEFT JOIN aircraft ac ON ac.airline_id = al.id
LEFT JOIN flight_turnaround ft ON ft.aircraft_id = ac.id
GROUP BY al.id, al.iata_code, al.name
ORDER BY total_turnarounds DESC;

GRANT SELECT ON vw_airline_turnaround_summary TO analytics_viewer;
SELECT * FROM vw_airline_turnaround_summary LIMIT 5;
ROLLBACK;
```

### Сценарій 3. Додати тригер, який забороняє встановлювати `payment_terms_days > 90` для договорів у статусі `'Active'`
```sql
BEGIN;
CREATE OR REPLACE FUNCTION fn_trg_limit_active_contract_terms()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    IF NEW.status = 'Active' AND NEW.payment_terms_days > 90 THEN
        RAISE EXCEPTION '[БП-2] Активний договір не може мати відстрочку понад 90 днів (отримано %).',
            NEW.payment_terms_days;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_limit_active_contract_terms
    BEFORE INSERT OR UPDATE ON handling_contract
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_limit_active_contract_terms();

-- Перевірка позитивного запису:
UPDATE handling_contract SET payment_terms_days = 45 WHERE id = 13;
ROLLBACK;
```

### Сценарій 4. Додати функцію швидкої статистики нарядів за авіакомпанією
```sql
BEGIN;
CREATE OR REPLACE FUNCTION fn_airline_order_summary(p_iata_code VARCHAR)
RETURNS TABLE (
    service_code VARCHAR(20),
    orders_count BIGINT,
    total_qty    NUMERIC(14,2)
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT st.code, COUNT(so.id), COALESCE(SUM(so.quantity), 0)
      FROM airline al
      JOIN aircraft ac ON ac.airline_id = al.id
      JOIN flight_turnaround ft ON ft.aircraft_id = ac.id
      JOIN service_order so ON so.turnaround_id = ft.id
      JOIN service_type st ON st.id = so.service_type_id
     WHERE al.iata_code = p_iata_code
       AND so.status = 'Completed'
     GROUP BY st.code
     ORDER BY COUNT(so.id) DESC;
$$;

GRANT EXECUTE ON FUNCTION fn_airline_order_summary(VARCHAR) TO analytics_viewer;
SELECT * FROM fn_airline_order_summary('LH') LIMIT 5;
ROLLBACK;
```

### Сценарій 5. Додати спеціалізований частковий покривний індекс і перевірити план у `EXPLAIN (ANALYZE, BUFFERS)`
```sql
BEGIN;
CREATE INDEX idx_tmp_delay_ground_handler
    ON delay_incident (turnaround_id, delay_minutes)
    INCLUDE (delay_code_id)
    WHERE responsible_party = 'GroundHandler';

ANALYZE delay_incident;

EXPLAIN (ANALYZE, BUFFERS)
SELECT turnaround_id, delay_code_id, delay_minutes
  FROM delay_incident
 WHERE responsible_party = 'GroundHandler'
   AND turnaround_id BETWEEN 100 AND 200;
ROLLBACK;
```
