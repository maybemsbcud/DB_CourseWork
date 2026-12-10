# 7 РОБОТА З БАЗОЮ ДАНИХ

## 7.1 SQL-запити

Для всебічної перевірки функціональної повноти спроєктованої бази даних та задоволення інформаційних потреб диспетчерської служби, керівників змін на пероні, відділу білінгу й аналітиків розроблено комплекс із 22 аналітичних та оперативних SELECT-запитів (Q01–Q22) у скрипті sql/07_queries.sql. Кожен запит об’єднує щонайменше дві таблиці, використовує детерміноване сортування ORDER BY і реалізує бізнес-логіку предметної області з прив’язкою до бізнес-правил БП-1 – БП-18. У комплексі представлено сім різних типів підзапитів (EXISTS, NOT EXISTS, корельований підзапит у HAVING, скалярний підзапит у SELECT, похідна таблиця у FROM, IN, предикат > ALL), узагальнені табличні вирази CTE (WITH), віконні функції (RANK, DENSE_RANK, LAG, SUM OVER) та фільтровану агрегацію COUNT FILTER.

Повні тексти всіх SQL-скриптів розміщено у додатку А, а розширені таблиці з першими 10 рядками результатів кожного запиту – у додатку Б. Нижче для кожного з 22 запитів наведено призначення, відповідні бізнес-правила, словесний опис, текст SQL-запиту та фактичні результати виконання на еталонному наборі даних (126 534 рядки).

### Запит Q01 – Реєстр активних договорів SGHA та флоту авіакомпаній

Призначення: оперативний контроль чинних у 2026 році договорів наземного обслуговування, складу флоту авіакомпаній та залишку строку дії укладених контрактів.

Бізнес-правила: БП-1, БП-2.

Словесний опис: запит поєднує таблиці airline та handling_contract внутрішнім з’єднанням INNER JOIN і приєднує aircraft через LEFT JOIN, групує рядки за кожною авіакомпанією та її активним договором, підраховує загальну і активну кількість повітряних суден із використанням COUNT FILTER та обчислює залишок днів дії контракту відносно 2026-12-10.

```sql
SELECT
    al.iata_code,
    al.icao_code,
    al.name AS airline_name,
    al.country,
    hc.contract_number,
    hc.valid_from,
    hc.valid_to,
    (hc.valid_to - DATE '2026-12-10') AS days_remaining,
    hc.payment_terms_days,
    COUNT(a.id) AS total_aircraft,
    COUNT(a.id) FILTER (WHERE a.status = 'Active') AS active_aircraft
FROM airline al
JOIN handling_contract hc ON hc.airline_id = al.id
LEFT JOIN aircraft a ON a.airline_id = al.id
WHERE hc.status = 'Active'
GROUP BY al.id, al.iata_code, al.icao_code, al.name, al.country,
         hc.contract_number, hc.valid_from, hc.valid_to, hc.payment_terms_days
ORDER BY al.iata_code ASC;
```

Фактичний результат виконання: повернуто 12 рядків; зокрема для авіакомпанії AF (AFR, Air France) за договором SGHA-2026-01019 зафіксовано 4 борти (усі Active, 386 днів до завершення), для LH (DLH, Lufthansa) за договором SGHA-2026-01014 – 5 бортів (4 Active), для PS (AUI, Ukraine International Airlines) за договором SGHA-2026-01013 – 5 бортів (4 Active). Повну вибірку наведено у додатку Б.

### Запит Q02 – Завантаженість місць стоянок за терміналами та типами

Призначення: аналіз використання перонної інфраструктури аеропорту за терміналами, типами стоянок і статусами обслуговування візитів ПС.

Бізнес-правила: БП-3, БП-4.

Словесний опис: запит об’єднує довідники stand, terminal і stand_type за допомогою INNER JOIN та приєднує журнал розворотів flight_turnaround через LEFT JOIN, щоб врахувати й неактивні стоянки у статусі Maintenance або Closed; агрегація COUNT FILTER поділяє візити на завершені (Departed), активні/заплановані та скасовані.

```sql
SELECT
    t.code AS terminal_code,
    st.name AS stand_type_name,
    s.stand_number,
    s.max_wingspan_category,
    s.status AS stand_status,
    COUNT(ft.id) AS total_turnarounds,
    COUNT(ft.id) FILTER (WHERE ft.status = 'Departed') AS departed_count,
    COUNT(ft.id) FILTER (WHERE ft.status IN ('Planned', 'Arrived', 'InProgress', 'Completed')) AS active_or_planned_count,
    COUNT(ft.id) FILTER (WHERE ft.status = 'Cancelled') AS cancelled_count
FROM stand s
JOIN terminal t ON t.id = s.terminal_id
JOIN stand_type st ON st.id = s.stand_type_id
LEFT JOIN flight_turnaround ft ON ft.stand_id = s.id
GROUP BY t.code, st.name, s.stand_number, s.max_wingspan_category, s.status
ORDER BY t.code ASC, total_turnarounds DESC, s.stand_number ASC;
```

Фактичний результат виконання: повернуто 30 рядків (усі стоянки аеропорту); найбільше навантаження має вантажна стоянка CARGO C02 (категорія F, 551 візит: 416 Departed, 125 активних/запланованих, 10 Cancelled), C01 (503 візити) та контактна стоянка T1 105 (190 візитів). Повну вибірку наведено у додатку Б.

### Запит Q03 – План і статус виконання нарядів по рейсах у 5-денному вікні

Призначення: вибірка всіх нескасованих нарядів на обслуговування рейсів у фіксованому 5-денному діапазоні 10–15 жовтня 2026 року (контрольний запит Benchmark #5 для індексної оптимізації).

Бізнес-правила: БП-4, БП-5, БП-6.

Словесний опис: запит виконує багатотабличне внутрішнє з’єднання flight_turnaround, aircraft, airline, service_order та service_type, фільтрує інтервал планового прибуття і виключає скасовані візити й наряди, сортуючи результат хронологічно.

```sql
SELECT
    ft.id AS turnaround_id,
    ft.scheduled_arrival,
    ft.flight_category,
    ft.status AS turnaround_status,
    al.iata_code AS airline_iata,
    a.registration_number,
    so.id AS service_order_id,
    stype.code AS service_code,
    stype.name AS service_name,
    so.status AS order_status,
    so.quantity
FROM flight_turnaround ft
JOIN aircraft a ON a.id = ft.aircraft_id
JOIN airline al ON al.id = a.airline_id
JOIN service_order so ON so.turnaround_id = ft.id
JOIN service_type stype ON stype.id = so.service_type_id
WHERE ft.scheduled_arrival >= TIMESTAMPTZ '2026-10-10 00:00:00+00'
  AND ft.scheduled_arrival < TIMESTAMPTZ '2026-10-15 00:00:00+00'
  AND ft.status <> 'Cancelled'
  AND so.status <> 'Cancelled'
ORDER BY ft.scheduled_arrival ASC, ft.id ASC, so.id ASC;
```

Фактичний результат виконання: повернуто 84 рядки; наприклад, для візиту 4963 (борт CV LX-KGC, 2026-10-10 12:06:00+00, Cargo, Departed) сформовано наряди STAIR-PAX (0.67), PAX-BUS (320.00), FUEL-JET (8.50), LAV-SRV (1.00) та PUSH-01 (1.00). Повну вибірку наведено у додатку Б.

### Запит Q04 – Оперативна черга активних і планових нарядів (10–13 грудня 2026)

Призначення: формування актуальної черги нарядів у статусах Planned, Assigned, InProgress на найближчі 72 години для диспетчерського контролю (контрольний запит Benchmark #1).

Бізнес-правила: БП-6.

Словесний опис: запит об’єднує service_order, flight_turnaround, aircraft, airline, service_type (INNER JOIN) та приєднує stand через LEFT JOIN, відбирає лише активні та планові статуси наряду в 3-добовому вікні з високою селективністю.

```sql
SELECT
    so.id AS service_order_id,
    so.planned_start,
    so.status AS order_status,
    so.quantity,
    stype.code AS service_code,
    stype.name AS service_name,
    ft.arrival_flight_number,
    ft.departure_flight_number,
    al.iata_code AS airline_iata,
    a.registration_number,
    s.stand_number
FROM service_order so
JOIN flight_turnaround ft ON ft.id = so.turnaround_id
JOIN aircraft a ON a.id = ft.aircraft_id
JOIN airline al ON al.id = a.airline_id
JOIN service_type stype ON stype.id = so.service_type_id
LEFT JOIN stand s ON s.id = ft.stand_id
WHERE so.status IN ('Planned', 'Assigned', 'InProgress')
  AND so.planned_start >= TIMESTAMPTZ '2026-12-10 00:00:00+00'
  AND so.planned_start < TIMESTAMPTZ '2026-12-13 00:00:00+00'
ORDER BY so.planned_start ASC, so.id ASC;
```

Фактичний результат виконання: повернуто 626 рядків; зокрема наряд 27618 (2026-12-10 00:07:00+00, Planned, GPU-PWR, рейс OS7313/OS7314, стоянка 201), наряд 27619 (Assigned, PUSH-01) та наряд 27630 (InProgress, CATER-ULD, CV7319/CV7320, стоянка 202). Повну вибірку наведено у додатку Б.

### Запит Q05 – Борти з перевищенням планового розвороту та зафіксованими затримками

Призначення: виявлення повітряних суден, що допускали перевищення планового часу вильоту у поєднанні із зареєстрованими інцидентами затримок.

Бізнес-правила: БП-5, БП-14.

Словесний опис: запит поєднує aircraft, airline, aircraft_type і flight_turnaround, застосовує корельований підзапит #1 (EXISTS) до таблиці delay_incident для перевірки наявності інциденту затримки на конкретному візиті ПС, та обчислює середнє і максимальне відхилення фактичного вильоту від планового.

```sql
SELECT
    al.iata_code AS airline_iata,
    a.registration_number,
    at.icao_code AS aircraft_type_icao,
    COUNT(ft.id) AS delayed_turnarounds_count,
    ROUND(AVG(EXTRACT(EPOCH FROM (ft.actual_departure - ft.scheduled_departure)) / 60.0), 1) AS avg_departure_overrun_min,
    MAX(ft.actual_departure - ft.scheduled_departure) AS max_overrun_interval
FROM aircraft a
JOIN airline al ON al.id = a.airline_id
JOIN aircraft_type at ON at.id = a.aircraft_type_id
JOIN flight_turnaround ft ON ft.aircraft_id = a.id
WHERE ft.actual_departure IS NOT NULL
  AND ft.actual_departure > ft.scheduled_departure
  AND EXISTS (
      SELECT 1
      FROM delay_incident di
      WHERE di.turnaround_id = ft.id
  )
GROUP BY al.iata_code, a.registration_number, at.icao_code
ORDER BY delayed_turnarounds_count DESC, avg_departure_overrun_min DESC, a.registration_number ASC;
```

Фактичний результат виконання: повернуто 47 рядків; лідерами за кількістю затриманих розворотів є борт EK A6-BLV (B738, 39 випадків, середнє перевищення 9.1 хв, максимум 20 хв) та FR EI-JVH (A359, 39 випадків, 8.4 хв). Повну вибірку наведено у додатку Б.

### Запит Q06 – Агрегований пул виконаних, але ще не білінгованих нарядів

Призначення: формування переліку завершених у IV кварталі 2026 року нарядів, які підлягають включенню до майбутніх рахунків-фактур.

Бізнес-правила: БП-17, БП-18.

Словесний опис: запит об’єднує service_order, flight_turnaround, aircraft, airline і service_type, відбирає наряди у статусі Completed за жовтень–грудень 2026 року та використовує підзапит #2 (NOT EXISTS) до таблиці invoice_line для відсіювання вже виставлених на оплату нарядів.

```sql
SELECT
    al.iata_code AS airline_iata,
    al.name AS airline_name,
    stype.code AS service_code,
    stype.name AS service_name,
    COUNT(so.id) AS unbilled_orders_count,
    SUM(so.quantity) AS total_unbilled_quantity,
    MIN(so.planned_start)::DATE AS earliest_service_date,
    MAX(so.planned_start)::DATE AS latest_service_date
FROM service_order so
JOIN flight_turnaround ft ON ft.id = so.turnaround_id
JOIN aircraft a ON a.id = ft.aircraft_id
JOIN airline al ON al.id = a.airline_id
JOIN service_type stype ON stype.id = so.service_type_id
WHERE so.status = 'Completed'
  AND so.planned_start >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
  AND so.planned_start < TIMESTAMPTZ '2027-01-01 00:00:00+00'
  AND NOT EXISTS (
      SELECT 1
      FROM invoice_line il
      WHERE il.service_order_id = so.id
  )
GROUP BY al.iata_code, al.name, stype.code, stype.name
ORDER BY unbilled_orders_count DESC, al.iata_code ASC, stype.code ASC;
```

Фактичний результат виконання: повернуто 206 груп; зокрема для Qatar Airways (QR) по послузі ENG-WARM зафіксовано 27 невиставлених нарядів (обсяг 801.00 за 2026-10-01 – 2026-12-19), а для Emirates (EK) – 21 наряд ENG-WARM та 20 нарядів GPU-PWR. Повну вибірку наведено у додатку Б.

### Запит Q07 – Працівники з навантаженням вище середнього за посадою

Призначення: виявлення перевантаженого перонного персоналу, чия інтенсивність залучення у IV кварталі 2026 року перевищує середнє значення для відповідної посади.

Бізнес-правила: БП-7, БП-8, БП-9.

Словесний опис: запит об’єднує employee, crew_assignment, employee_role і role, агрегує кількість унікальних призначень кожного працівника та їхній перелік штатних ролей через STRING_AGG, порівнюючи навантаження у блоці HAVING через підзапит #3 (корельований підзапит із групою по e.position).

```sql
SELECT
    e.id AS employee_id,
    e.personnel_number,
    e.full_name,
    e.position,
    e.permit_category,
    STRING_AGG(DISTINCT r.name, ', ' ORDER BY r.name) AS assigned_roles,
    COUNT(DISTINCT ca.id) AS q4_assignments_count
FROM employee e
JOIN crew_assignment ca ON ca.employee_id = e.id
JOIN employee_role er ON er.employee_id = e.id
JOIN role r ON r.id = er.role_id
WHERE ca.started_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
  AND ca.started_at < TIMESTAMPTZ '2027-01-01 00:00:00+00'
GROUP BY e.id, e.personnel_number, e.full_name, e.position, e.permit_category
HAVING COUNT(DISTINCT ca.id) > (
    SELECT AVG(sub.emp_cnt)
    FROM (
        SELECT COUNT(ca2.id) AS emp_cnt
        FROM employee e2
        JOIN crew_assignment ca2 ON ca2.employee_id = e2.id
        WHERE e2.position = e.position
          AND ca2.started_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
          AND ca2.started_at < TIMESTAMPTZ '2027-01-01 00:00:00+00'
        GROUP BY e2.id
    ) sub
)
ORDER BY q4_assignments_count DESC, e.personnel_number ASC;
```

Фактичний результат виконання: повернуто 18 рядків; максимальну кількість змін серед працівників, що перевищили середнє за посадою, мають EMP-0020 Коваленко Олег (Ramp Shift Supervisor, L4_FUEL_DEICE, 297 змін), EMP-0022 Сидоренко Дмитро (296 змін) та EMP-0064 Савченко Роман (296 змін). Повну вибірку наведено у додатку Б.

### Запит Q08 – Тижневий табель залучення перонних працівників (01–08 листопада 2026)

Призначення: розрахунок фактично відпрацьованих годин і кількості нарядів перонної бригади за тижневий інтервал (контрольний запит Benchmark #2).

Бізнес-правила: БП-8, БП-9.

Словесний опис: запит поєднує crew_assignment, employee, service_order і service_type, фільтрує тижневий інтервал 2026-11-01 – 2026-11-08 за полем started_at і підраховує сумарну тривалість змін у годинах за допомогою EXTRACT(EPOCH).

```sql
SELECT
    e.id AS employee_id,
    e.personnel_number,
    e.full_name,
    e.position,
    COUNT(ca.service_order_id) AS orders_count,
    ROUND(SUM(EXTRACT(EPOCH FROM (ca.finished_at - ca.started_at)) / 3600.0), 2) AS total_hours_worked
FROM crew_assignment ca
JOIN employee e ON e.id = ca.employee_id
JOIN service_order so ON so.id = ca.service_order_id
JOIN service_type stype ON stype.id = so.service_type_id
WHERE ca.started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND ca.started_at < TIMESTAMPTZ '2026-11-08 00:00:00+00'
GROUP BY e.id, e.personnel_number, e.full_name, e.position
ORDER BY total_hours_worked DESC, orders_count DESC, e.personnel_number ASC;
```

Фактичний результат виконання: повернуто 38 рядків; найбільше тижневе завантаження зафіксовано в EMP-0069 Шевченко Віталій (11 нарядів, 5.25 год), EMP-0071 Павленко Андрій (11 нарядів, 4.85 год) та EMP-0067 Руденко Олена (10 нарядів, 4.75 год). Повну вибірку наведено у додатку Б.

### Запит Q09 – Напрацювання спецтехніки GSE у порівнянні із середнім по типу

Призначення: балансування ресурсу наземної спецтехніки шляхом зіставлення сумарних мотогодин кожної справної одиниці із середнім показником її типу GSE.

Бізнес-правила: БП-10, БП-11.

Словесний опис: запит поєднує equipment, equipment_type (INNER JOIN) та equipment_assignment (LEFT JOIN) для всіх справних одиниць (Serviceable) і обчислює еталонне середнє по типу обладнання за допомогою підзапиту #4 (корельований скалярний підзапит у списку SELECT).

```sql
SELECT
    eq.inventory_number,
    et.name AS equipment_type_name,
    eq.model,
    COUNT(ea.id) AS total_assignments,
    ROUND(COALESCE(SUM(ea.engine_hours_used), 0), 2) AS total_engine_hours,
    ROUND((
        SELECT AVG(eq_totals.unit_hours)
        FROM (
            SELECT COALESCE(SUM(ea2.engine_hours_used), 0) AS unit_hours
            FROM equipment eq2
            LEFT JOIN equipment_assignment ea2 ON ea2.equipment_id = eq2.id
            WHERE eq2.equipment_type_id = eq.equipment_type_id
              AND eq2.status = 'Serviceable'
            GROUP BY eq2.id
        ) eq_totals
    ), 2) AS type_avg_engine_hours
FROM equipment eq
JOIN equipment_type et ON et.id = eq.equipment_type_id
LEFT JOIN equipment_assignment ea ON ea.equipment_id = eq.id
WHERE eq.status = 'Serviceable'
GROUP BY eq.id, eq.inventory_number, et.id, et.name, eq.model, eq.equipment_type_id
ORDER BY total_engine_hours DESC, eq.inventory_number ASC;
```

Фактичний результат виконання: повернуто 54 рядки (усі справні одиниці GSE); наприклад, GSE-04-004 (Ground Power Unit (GPU), Houchin 690 GPU) має 541 призначення і 282.65 мотогодин при середньому по типу 275.56, а GSE-03-051 (Passenger Stairs) – 656 призначень і 272.16 мотогодин при середньому 268.17. Повну вибірку наведено у додатку Б.

### Запит Q10 – Рейтинг авіакомпаній за перевищенням норми часу розвороту

Призначення: оцінка фактичного запасу тривалості наземного обслуговування відносно мінімального нормативу min_turnaround_min у розрізі перевізників.

Бізнес-правила: БП-5.

Словесний опис: у підзапиті #5 (похідна таблиця у секції FROM) агрегуються середня фактична тривалість розвороту та середній норматив для кожної авіакомпанії на основі flight_turnaround, aircraft, airline і aircraft_type, після чого зовнішній запит обчислює різницю avg_buffer_above_norm_min.

```sql
SELECT
    stats.airline_iata,
    stats.airline_name,
    stats.completed_turnarounds,
    stats.avg_actual_min,
    stats.avg_norm_min,
    ROUND(stats.avg_actual_min - stats.avg_norm_min, 1) AS avg_buffer_above_norm_min
FROM (
    SELECT
        al.iata_code AS airline_iata,
        al.name AS airline_name,
        COUNT(ft.id) AS completed_turnarounds,
        ROUND(AVG(EXTRACT(EPOCH FROM (ft.actual_departure - ft.actual_arrival)) / 60.0), 1) AS avg_actual_min,
        ROUND(AVG(at.min_turnaround_min), 1) AS avg_norm_min
    FROM flight_turnaround ft
    JOIN aircraft a ON a.id = ft.aircraft_id
    JOIN airline al ON al.id = a.airline_id
    JOIN aircraft_type at ON at.id = a.aircraft_type_id
    WHERE ft.actual_arrival IS NOT NULL
      AND ft.actual_departure IS NOT NULL
    GROUP BY al.iata_code, al.name
) stats
ORDER BY avg_buffer_above_norm_min DESC, stats.airline_iata ASC;
```

Фактичний результат виконання: повернуто 12 рядків (усі перевізники); найвищий середній резерв часу понад норматив має PS (Ukraine International Airlines: 449 розворотів, 83.5 хв фактично проти 36.2 хв норми, запас +47.3 хв) та AF (Air France: +47.0 хв). Повну вибірку наведено у додатку Б.

### Запит Q11 – Завантаження спецтехніки GSE за два тижні листопада 2026

Призначення: формування звіту з утилізації та напрацювання мотогодин кожної залученої одиниці спецтехніки за 14-денний період (контрольний запит Benchmark #3).

Бізнес-правила: БП-10, БП-11.

Словесний опис: запит поєднує equipment_assignment, equipment і equipment_type у вузькому діапазоні дат 2026-11-01 – 2026-11-15 за індексованим полем assigned_from і групує показники за інвентарним номером та типом техніки.

```sql
SELECT
    eq.id AS equipment_id,
    eq.inventory_number,
    et.name AS equipment_type_name,
    COUNT(ea.service_order_id) AS assignments_count,
    ROUND(SUM(ea.engine_hours_used), 2) AS total_engine_hours
FROM equipment_assignment ea
JOIN equipment eq ON eq.id = ea.equipment_id
JOIN equipment_type et ON et.id = eq.equipment_type_id
WHERE ea.assigned_from >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND ea.assigned_from < TIMESTAMPTZ '2026-11-15 00:00:00+00'
GROUP BY eq.id, eq.inventory_number, et.name
ORDER BY total_engine_hours DESC, assignments_count DESC, eq.inventory_number ASC;
```

Фактичний результат виконання: повернуто 54 рядки; лідерами за 2-тижневе напрацювання є GSE-03-051 (Passenger Stairs, 9 призначень, 4.12 мотогодин), GSE-03-027 (9 призначень, 3.99 мотогодин) та GSE-04-012 (GPU, 8 призначень, 3.91 мотогодин). Повну вибірку наведено у додатку Б.

### Запит Q12 – Інспектори, що виконували повірку спецтехніки підвищеної небезпеки

Призначення: контроль повноважень інспекторів, які проводили технічний огляд тягачів (L3_TOW) і паливно-обливної спецтехніки (L4_FUEL_DEICE).

Бізнес-правила: БП-7, БП-8, БП-12.

Словесний опис: запит об’єднує журнал актів equipment_inspection із таблицями employee, equipment і equipment_type, відбирає лише авторів, що входять до множини штатної ролі GSEInspector через підзапит #6 (IN), та підраховує кількість успішних і провалених повірок.

```sql
SELECT
    e.personnel_number,
    e.full_name,
    et.required_permit_category,
    COUNT(ei.id) AS inspections_count,
    COUNT(ei.id) FILTER (WHERE ei.result = 'Passed') AS passed_count,
    COUNT(ei.id) FILTER (WHERE ei.result <> 'Passed') AS non_passed_count,
    MAX(ei.inspection_date) AS last_inspection_date
FROM equipment_inspection ei
JOIN employee e ON e.id = ei.inspector_id
JOIN equipment eq ON eq.id = ei.equipment_id
JOIN equipment_type et ON et.id = eq.equipment_type_id
WHERE ei.inspector_id IN (
    SELECT er.employee_id
    FROM employee_role er
    JOIN role r ON r.id = er.role_id
    WHERE r.name = 'GSEInspector'
)
  AND et.required_permit_category IN ('L3_TOW', 'L4_FUEL_DEICE')
GROUP BY e.personnel_number, e.full_name, et.required_permit_category
ORDER BY inspections_count DESC, e.personnel_number ASC, et.required_permit_category ASC;
```

Фактичний результат виконання: повернуто 12 рядків; зокрема інспектори EMP-0013 Лисенко Катерина та EMP-0014 Іваненко Максим провели по 9 повірок категорії L3_TOW (усі Passed), а EMP-0010 Мороз Марія і EMP-0011 Павленко Андрій – по 8 повірок L4_FUEL_DEICE (7 Passed, 1 не пройдена). Повну вибірку наведено у додатку Б.

### Запит Q13 – Послуги для широкофюзеляжних ПС E із тарифом вище всіх послуг Cabin & Catering

Призначення: виявлення найбільш дороговартісних сервісних позицій прайсу 2026 року для великих широкофюзеляжних ПС категорії E.

Бізнес-правила: БП-13.

Словесний опис: запит поєднує service_tariff, service_type і service_category та використовує підзапит #7 із кванторним порівнянням > ALL, вибираючи чинні безстрокові тарифи категорії E, ставка яких перевищує кожен тариф категорії Cabin & Catering для тієї ж категорії ПС.

```sql
SELECT
    sc.name AS service_category_name,
    stype.code AS service_code,
    stype.name AS service_name,
    stype.measurement_unit,
    st.unit_price,
    st.currency,
    st.valid_from
FROM service_tariff st
JOIN service_type stype ON stype.id = st.service_type_id
JOIN service_category sc ON sc.id = stype.service_category_id
WHERE st.wingspan_category = 'E'
  AND st.valid_to IS NULL
  AND st.unit_price > ALL (
      SELECT st_cc.unit_price
      FROM service_tariff st_cc
      JOIN service_type stype_cc ON stype_cc.id = st_cc.service_type_id
      JOIN service_category sc_cc ON sc_cc.id = stype_cc.service_category_id
      WHERE sc_cc.name = 'Cabin & Catering'
        AND st_cc.wingspan_category = 'E'
        AND st_cc.valid_to IS NULL
  )
ORDER BY st.unit_price DESC, stype.code ASC;
```

Фактичний результат виконання: повернуто 3 рядки – ASU-START (Air Start Unit Engine Support, 312.48 USD), TECH-TRN (Transit Line Technical Check, 277.76 USD) та PUSH-01 (Aircraft Pushback & Towing, 251.72 USD). Повну вибірку наведено у додатку Б.

### Запит Q14 – Топ-3 найдохідніші послуги в кожній категорії за 2024–2026 роки

Призначення: визначення найбільш дохідних видів послуг у межах кожної категорії SGHA за фактичними позиціями рахунків-фактур.

Бізнес-правила: БП-6, БП-17.

Словесний опис: запит побудовано на основі двох каскадних узагальнених табличних виразів CTE (WITH service_revenue, ranked_services), що агрегують таблиці invoice_line, service_order, service_type, service_category і застосовують віконну функцію RANK() OVER (PARTITION BY category_name ORDER BY total_revenue DESC).

```sql
WITH service_revenue AS (
    SELECT
        sc.name AS category_name,
        stype.code AS service_code,
        stype.name AS service_name,
        COUNT(il.id) AS billed_orders_count,
        SUM(il.line_amount) AS total_revenue
    FROM invoice_line il
    JOIN service_order so ON so.id = il.service_order_id
    JOIN service_type stype ON stype.id = so.service_type_id
    JOIN service_category sc ON sc.id = stype.service_category_id
    GROUP BY sc.name, stype.code, stype.name
),
ranked_services AS (
    SELECT
        category_name,
        service_code,
        service_name,
        billed_orders_count,
        total_revenue,
        RANK() OVER (PARTITION BY category_name ORDER BY total_revenue DESC) AS category_rank
    FROM service_revenue
)
SELECT
    category_name,
    category_rank,
    service_code,
    service_name,
    billed_orders_count,
    total_revenue
FROM ranked_services
WHERE category_rank <= 3
ORDER BY category_name ASC, category_rank ASC, service_code ASC;
```

Фактичний результат виконання: повернуто 16 рядків по 6 категоріях послуг; лідерами виручки є PRM-ASST у Passenger & Baggage (4 649 715.99 USD), ANTIICE-4 у De-icing & Winter (3 722 262.37 USD) та FUEL-JET у Fueling (1 311 111.52 USD). Повну вибірку наведено у додатку Б.

### Запит Q15 – Аудит повірок і виявлення проблемної спецтехніки GSE

Призначення: інвентаризаційний аудит обладнання, виведеного з експлуатації, або такого, що має прострочені чи негативні акти технічного огляду.

Бізнес-правила: БП-10, БП-12.

Словесний опис: запит поєднує equipment, equipment_type (INNER JOIN) та equipment_inspection (LEFT JOIN), підраховує загальну, успішну і неуспішну кількість оглядів через COUNT FILTER, а в секції HAVING відбирає одиниці зі статусом відмінним від Serviceable або з простроченими чи проваленими повірками.

```sql
SELECT
    eq.inventory_number,
    et.name AS equipment_type_name,
    eq.model,
    eq.status AS equipment_status,
    COUNT(ei.id) AS total_inspections,
    COUNT(ei.id) FILTER (WHERE ei.result = 'Passed') AS passed_inspections,
    COUNT(ei.id) FILTER (WHERE ei.result <> 'Passed') AS failed_or_cond_inspections,
    MAX(ei.valid_until) AS latest_valid_until
FROM equipment eq
JOIN equipment_type et ON et.id = eq.equipment_type_id
LEFT JOIN equipment_inspection ei ON ei.equipment_id = eq.id
GROUP BY eq.id, eq.inventory_number, et.name, eq.model, eq.status
HAVING eq.status <> 'Serviceable'
    OR MAX(ei.valid_until) IS NULL
    OR MAX(ei.valid_until) < DATE '2026-12-10'
    OR COUNT(ei.id) FILTER (WHERE ei.result <> 'Passed') > 0
ORDER BY eq.status ASC, latest_valid_until ASC NULLS FIRST, eq.inventory_number ASC;
```

Фактичний результат виконання: повернуто 6 рядків, що точно відповідає 6 неробочим одиницям у тестовому датасеті: 2 у статусі InspectionExpired (GSE-02-058, GSE-03-059 із терміном до 2026-06-30), 1 у статусі Retired (GSE-05-060) та 3 у статусі UnderRepair (GSE-01-057, GSE-07-055, GSE-08-056). Повну вибірку наведено у додатку Б.

### Запит Q16 – Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026

Призначення: формування деталізованої розшифровки білінгового акту для конкретної авіакомпанії (LH) за звітний місяць жовтень 2026 року (контрольний запит Benchmark #4).

Бізнес-правила: БП-16, БП-17, БП-18.

Словесний опис: запит поєднує 6 таблиць (airline, handling_contract, invoice, invoice_line, service_order, service_type) за високоселективною умовою по коду IATA перевізника і даті виставлення рахунку.

```sql
SELECT
    al.iata_code AS airline_iata,
    hc.contract_number,
    i.invoice_number,
    i.issue_date,
    i.status AS invoice_status,
    il.service_order_id,
    il.tariff_id,
    stype.code AS service_code,
    stype.name AS service_name,
    il.line_amount
FROM airline al
JOIN handling_contract hc ON hc.airline_id = al.id
JOIN invoice i ON i.contract_id = hc.id
JOIN invoice_line il ON il.invoice_id = i.id
JOIN service_order so ON so.id = il.service_order_id
JOIN service_type stype ON stype.id = so.service_type_id
WHERE al.iata_code = 'LH'
  AND i.issue_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
ORDER BY i.issue_date ASC, i.invoice_number ASC, il.service_order_id ASC;
```

Фактичний результат виконання: повернуто 64 рядки за рахунком INV-2026-010394 (2026-10-31, Paid, договір SGHA-2026-01014), включаючи позиції GPU-PWR (79.80 USD), WATER-SRV (280.88 USD), PAX-BUS (393.80 USD) та DEICE-T1 (2382.06 USD). Повну вибірку наведено у додатку Б.

### Запит Q17 – Помісячна виручка аеропорту з наростаючим підсумком (2024–2026)

Призначення: аналіз фінансової динаміки виставленої виручки служби наземного обслуговування помісячно та накопиченим підсумком.

Бізнес-правила: БП-2, БП-16.

Словесний опис: запит об’єднує invoice, handling_contract та airline, групує дані за місяцем через DATE_TRUNC('month', i.issue_date) і обчислює кумулятивну суму віконною функцією SUM(SUM(i.total_amount)) OVER (ORDER BY ...).

```sql
SELECT
    DATE_TRUNC('month', i.issue_date)::DATE AS billing_month,
    COUNT(i.id) AS invoices_count,
    SUM(i.total_amount) AS monthly_revenue,
    SUM(SUM(i.total_amount)) OVER (ORDER BY DATE_TRUNC('month', i.issue_date)) AS cumulative_revenue
FROM invoice i
JOIN handling_contract hc ON hc.id = i.contract_id
JOIN airline al ON al.id = hc.airline_id
WHERE i.status <> 'Cancelled'
GROUP BY DATE_TRUNC('month', i.issue_date)
ORDER BY billing_month ASC;
```

Фактичний результат виконання: повернуто 34 рядки (місяці з січня 2024 по жовтень 2026 року); у 2024-01 зафіксовано 10 рахунків на 352 864.00 USD, у 2024-02 виручка зросла до 472 699.20 USD (кумулятивно 825 563.20 USD), а за 10 місяців 2024 року досягла 4 724 145.28 USD. Повну вибірку наведено у додатку Б.

### Запит Q18 – Рейтинг авіакомпаній за затримками з вини хендлера (GroundHandler)

Призначення: визначення перевізників, чиї рейси зазнавали найбільших затримок з вини служби наземного обслуговування, для адресного покращення SLA.

Бізнес-правила: БП-14, БП-15.

Словесний опис: у CTE handler_delays агрегуються інциденти з таблиць delay_incident, delay_code, flight_turnaround, aircraft і airline за фільтром responsible_party = 'GroundHandler', а зовнішній запит формує рейтинг без пропусків через DENSE_RANK() OVER та частку у відсотках через SUM() OVER ().

```sql
WITH handler_delays AS (
    SELECT
        al.iata_code AS airline_iata,
        al.name AS airline_name,
        COUNT(di.id) AS incidents_count,
        SUM(di.delay_minutes) AS total_delay_minutes
    FROM delay_incident di
    JOIN delay_code dc ON dc.id = di.delay_code_id
    JOIN flight_turnaround ft ON ft.id = di.turnaround_id
    JOIN aircraft a ON a.id = ft.aircraft_id
    JOIN airline al ON al.id = a.airline_id
    WHERE di.responsible_party = 'GroundHandler'
    GROUP BY al.iata_code, al.name
)
SELECT
    DENSE_RANK() OVER (ORDER BY total_delay_minutes DESC) AS delay_rank,
    airline_iata,
    airline_name,
    incidents_count,
    total_delay_minutes,
    ROUND((total_delay_minutes * 100.0) / SUM(total_delay_minutes) OVER (), 2) AS share_pct
FROM handler_delays
ORDER BY delay_rank ASC, airline_iata ASC;
```

Фактичний результат виконання: повернуто 12 рядків; перші три позиції займають FR (Ryanair, 88 інцидентів, 3793 хв, 11.21%), QR (Qatar Airways, 88 інцидентів, 3577 хв, 10.58%) та W6 (Wizz Air, 73 інциденти, 3180 хв, 9.40%). Повну вибірку наведено у додатку Б.

### Запит Q19 – Вплив видів наземних нарядів на затримки рейсів

Призначення: виявлення технологічних операцій (видів послуг), які найчастіше супроводжуються затримками рейсів за кодами IATA.

Бізнес-правила: БП-14, БП-15.

Словесний опис: запит поєднує 5 таблиць (delay_incident, service_order, service_type, delay_code, flight_turnaround) через INNER JOIN, що автоматично фокусує вибірку на інцидентах із прив’язкою до наряду (service_order_id IS NOT NULL), і фільтрує статистично значущі пари умовою HAVING COUNT(di.id) >= 5.

```sql
SELECT
    stype.code AS service_code,
    stype.name AS service_name,
    dc.iata_code AS primary_delay_code,
    COUNT(di.id) AS incidents_count,
    SUM(di.delay_minutes) AS total_delay_minutes,
    ROUND(AVG(di.delay_minutes), 1) AS avg_delay_minutes
FROM delay_incident di
JOIN service_order so ON so.id = di.service_order_id
JOIN service_type stype ON stype.id = so.service_type_id
JOIN delay_code dc ON dc.id = di.delay_code_id
JOIN flight_turnaround ft ON ft.id = di.turnaround_id
GROUP BY stype.code, stype.name, dc.iata_code
HAVING COUNT(di.id) >= 5
ORDER BY total_delay_minutes DESC, incidents_count DESC, stype.code ASC, dc.iata_code ASC;
```

Фактичний результат виконання: повернуто 46 рядків; найчастіше із затримками пов’язані пари MARSH-01 із кодом 36 (9 інцидентів, 375 хв), PUSH-01 із кодом 41 (8 інцидентів, 346 хв) та GPU-PWR із кодом 51 (6 інцидентів, 312 хв). Повну вибірку наведено у додатку Б.

### Запит Q20 – Фінансовий аудит дебіторських рахунків (Issued/Overdue) та звірка сум

Призначення: контроль дебіторської заборгованості та звірка контрольованого денормалізованого поля invoice.total_amount із фактичною сумою рядків invoice_line.

Бізнес-правила: БП-16, БП-17.

Словесний опис: запит об’єднує invoice, handling_contract, airline, employee та приєднує invoice_line через LEFT JOIN, відбираючи відкриті й прострочені рахунки (Issued, Overdue) із підрахунком розбіжності discrepancy_amount.

```sql
SELECT
    i.invoice_number,
    al.iata_code AS airline_iata,
    hc.contract_number,
    i.issue_date,
    i.due_date,
    i.status,
    e.full_name AS issued_by_name,
    COUNT(il.id) AS lines_count,
    i.total_amount AS header_total_amount,
    COALESCE(SUM(il.line_amount), 0.00) AS calculated_lines_sum,
    (i.total_amount - COALESCE(SUM(il.line_amount), 0.00)) AS discrepancy_amount
FROM invoice i
JOIN handling_contract hc ON hc.id = i.contract_id
JOIN airline al ON al.id = hc.airline_id
JOIN employee e ON e.id = i.issued_by_id
LEFT JOIN invoice_line il ON il.invoice_id = i.id
WHERE i.status IN ('Issued', 'Overdue')
GROUP BY i.id, i.invoice_number, al.iata_code, hc.contract_number,
         i.issue_date, i.due_date, i.status, e.full_name, i.total_amount
HAVING COUNT(il.id) > 0
ORDER BY i.due_date ASC, i.invoice_number ASC;
```

Фактичний результат виконання: повернуто 30 рядків (відкриті та прострочені рахунки, зокрема INV-2024-010044 для QR на 29 275.01 USD та INV-2024-010055 для OS на 38 894.61 USD), і для всіх 30 рахунків значення discrepancy_amount становить 0.00. Повну вибірку наведено у додатку Б.

### Запит Q21 – Динаміка тарифної сітки 2024–2026 для середньомагістральних ПС (C)

Призначення: ретроспективний аналіз індексації тарифів за роками для наймасовішої категорії середньомагістральних повітряних суден C.

Бізнес-правила: БП-13.

Словесний опис: запит поєднує service_tariff, service_type та service_category і використовує віконну функцію LAG() OVER (PARTITION BY st.service_type_id ORDER BY st.valid_from) для зіставлення поточної тарифної ставки з попереднім періодом та обчислення відсоткового приросту.

```sql
SELECT
    sc.name AS service_category_name,
    stype.code AS service_code,
    stype.name AS service_name,
    st.valid_from,
    st.unit_price,
    LAG(st.unit_price) OVER (PARTITION BY st.service_type_id ORDER BY st.valid_from) AS prev_unit_price,
    ROUND(
        ((st.unit_price - LAG(st.unit_price) OVER (PARTITION BY st.service_type_id ORDER BY st.valid_from)) * 100.0)
        / NULLIF(LAG(st.unit_price) OVER (PARTITION BY st.service_type_id ORDER BY st.valid_from), 0),
        2
    ) AS price_change_pct
FROM service_tariff st
JOIN service_type stype ON stype.id = st.service_type_id
JOIN service_category sc ON sc.id = stype.service_category_id
WHERE st.wingspan_category = 'C'
ORDER BY sc.name ASC, stype.code ASC, st.valid_from ASC;
```

Фактичний результат виконання: повернуто 60 рядків (20 послуг по 3 часові версії); наприклад, для послуги CABIN-CLN ціна змінилася зі 110.00 USD (2024) до 116.60 USD (+6.00% у 2025) і до 123.20 USD (+5.66% у 2026). Повну вибірку наведено у додатку Б.

### Запит Q22 – Верифікація ієрархії перонних допусків бригад і спецтехніки

Призначення: наскрізний аудит безпеки робіт шляхом перевірки достатності категорії допуску кожного призначеного виконавця до залученої на наряді спецтехніки GSE.

Бізнес-правила: БП-8, БП-10.

Словесний опис: запит поєднує 6 таблиць (service_order, crew_assignment, employee, equipment_assignment, equipment, equipment_type) для виконаних нарядів листопада–грудня 2026 року, ранжує рівні допуску (L1_RAMP..L4_FUEL_DEICE) через CASE та обмежує вибірку останніми 50 парами виконавець–техніка.

```sql
SELECT
    so.id AS service_order_id,
    so.planned_start,
    e.personnel_number,
    e.full_name,
    e.permit_category AS employee_permit,
    eq.inventory_number,
    et.required_permit_category AS required_permit,
    CASE
        WHEN (CASE e.permit_category WHEN 'L1_RAMP' THEN 1 WHEN 'L2_GSE' THEN 2 WHEN 'L3_TOW' THEN 3 WHEN 'L4_FUEL_DEICE' THEN 4 ELSE 0 END)
          >= (CASE et.required_permit_category WHEN 'L1_RAMP' THEN 1 WHEN 'L2_GSE' THEN 2 WHEN 'L3_TOW' THEN 3 WHEN 'L4_FUEL_DEICE' THEN 4 ELSE 0 END)
        THEN 'Compliant'
        ELSE 'Violation'
    END AS permit_compliance_check
FROM service_order so
JOIN crew_assignment ca ON ca.service_order_id = so.id
JOIN employee e ON e.id = ca.employee_id
JOIN equipment_assignment ea ON ea.service_order_id = so.id
JOIN equipment eq ON eq.id = ea.equipment_id
JOIN equipment_type et ON et.id = eq.equipment_type_id
WHERE so.status = 'Completed'
  AND so.planned_start >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
ORDER BY so.planned_start DESC, so.id DESC, e.personnel_number ASC, eq.inventory_number ASC
LIMIT 50;
```

Фактичний результат виконання: повернуто 50 рядків; усі перевірені призначення (зокрема EMP-0068 із допуском L4_FUEL_DEICE на GSE-08-016 та EMP-0026 із L4_FUEL_DEICE на тягач GSE-05-029 з вимогою L3_TOW) мають статус Compliant (0 порушень Violation). Повну вибірку наведено у додатку Б.

## 7.2 Функції та збережені процедури

Для інкапсуляції повторюваної бізнес-логіки, розрахункових алгоритмів і транзакційних робочих операцій у скрипті sql/05_functions_procedures.sql реалізовано 11 серверних програмних об’єктів: 6 збережених функцій (повертають скалярне значення або табличний набір RETURNS TABLE) та 5 збережених процедур (виконують транзакційні зміни через CALL). Усі функції й процедури закрито для загального доступу через REVOKE ALL ... FROM PUBLIC, а права EXECUTE видано вибірково за матрицею найменших привілеїв. Повний перелік об’єктів наведено в таблиці 7.1.

Таблиця 7.1 – Перелік збережених функцій та процедур бази даних

| № | Назва об’єкта | Тип / Режим безпеки | Ключові параметри | Бізнес-правила | Ролі з правом EXECUTE |
|---|---|---|---|---|---|
| 1 | fn_get_active_tariff | Функція, STABLE INVOKER | p_service_type_id, p_wingspan_category, p_on_date | БП-13 | db_admin, handling_dispatcher, billing_manager, analytics_viewer |
| 2 | fn_find_available_stands | Функція, STABLE INVOKER | p_aircraft_id, p_start_ts, p_end_ts | БП-3, БП-4 | db_admin, handling_dispatcher, ramp_supervisor, analytics_viewer |
| 3 | fn_calculate_turnaround_cost | Функція, STABLE INVOKER | p_turnaround_id | БП-13, БП-17 | db_admin, handling_dispatcher, billing_manager, analytics_viewer |
| 4 | fn_get_expiring_permits_and_inspections | Функція, STABLE DEFINER | p_days_ahead | БП-8, БП-10 | db_admin, handling_dispatcher, ramp_supervisor |
| 5 | fn_airline_delay_stats | Функція, STABLE INVOKER | p_airline_id, p_date_from, p_date_to | БП-14 | db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer |
| 6 | fn_equipment_utilization_rate | Функція, STABLE INVOKER | p_date_from, p_date_to | БП-11 | db_admin, handling_dispatcher, ramp_supervisor, analytics_viewer |
| 7 | sp_schedule_turnaround | Процедура, INVOKER | p_aircraft_id, p_stand_id, рейси, часи, INOUT p_turnaround_id | БП-3, БП-4, БП-5 | db_admin, handling_dispatcher |
| 8 | sp_create_service_order_with_resources | Процедура, INVOKER | p_turnaround_id, p_service_type_id, p_dispatcher_id, масиви ресурсів, INOUT p_service_order_id | БП-6 – БП-11 | db_admin, handling_dispatcher |
| 9 | sp_complete_service_order | Процедура, INVOKER | p_service_order_id, фактичні часи, p_actual_quantity, p_engine_hours | БП-6 | db_admin, handling_dispatcher, ramp_supervisor |
| 10 | sp_generate_invoice_for_contract | Процедура, INVOKER | p_contract_id, p_period_from, p_period_to, p_issued_by_id, OUT p_invoice_id | БП-16, БП-17, БП-18 | db_admin, billing_manager |
| 11 | sp_register_delay_incident | Процедура, INVOKER | p_turnaround_id, p_delay_code_id, p_reported_by_id, p_delay_minutes, INOUT p_incident_id | БП-14, БП-15 | db_admin, handling_dispatcher, ramp_supervisor |

Як видно з таблиці 7.1, функцію fn_get_expiring_permits_and_inspections оголошено з SECURITY DEFINER SET search_path = public, pg_temp (вона агрегує дані employee та equipment_inspection, тому на неї не надано EXECUTE для analytics_viewer). Функція fn_calculate_turnaround_cost працює в режимі SECURITY INVOKER і розраховує вартість через service_order та fn_get_active_tariff без звернення до закритих таблиць invoice/invoice_line, що дозволяє безпомилково викликати її ролі handling_dispatcher.

Особливу увагу приділено граничним умовам у функції fn_equipment_utilization_rate. У PostgreSQL вирази LEAST(NULL, p_date_to) і GREATEST(NULL, p_date_from) ігнорують NULL-операнд і повертають непорожнє значення межі періоду. Тому при LEFT JOIN таблиці equipment_assignment без фільтрації агрегату неробочі одиниці техніки отримували б фіктивне завантаження 100.00%. Застосування конструкції FILTER (WHERE ea.id IS NOT NULL) гарантує повернення 0.00 годин і 0.00% утилізації для техніки без призначень. Нижче наведено фрагмент реалізації функції fn_equipment_utilization_rate (повний текст усіх функцій і процедури білінгу sp_generate_invoice_for_contract із контролем збігу валют наведено у додатку А).

```sql
CREATE OR REPLACE FUNCTION fn_equipment_utilization_rate(
    p_date_from TIMESTAMPTZ,
    p_date_to   TIMESTAMPTZ
)
RETURNS TABLE (
    equipment_id         BIGINT,
    inventory_number     VARCHAR(30),
    equipment_type_name  VARCHAR(80),
    assignments_count    BIGINT,
    total_assigned_hours NUMERIC(10,2),
    total_engine_hours   NUMERIC(10,2),
    utilization_pct      NUMERIC(6,2)
)
LANGUAGE plpgsql STABLE SECURITY INVOKER
AS $$
DECLARE
    v_period_hours NUMERIC;
BEGIN
    IF p_date_to <= p_date_from THEN
        RAISE EXCEPTION 'Дата завершення періоду (%) має перевищувати дату початку (%).',
            p_date_to, p_date_from;
    END IF;
    v_period_hours := EXTRACT(EPOCH FROM (p_date_to - p_date_from)) / 3600.0;
    RETURN QUERY
    SELECT
        eq.id, eq.inventory_number, et.name,
        COUNT(ea.id)::BIGINT,
        ROUND(COALESCE(SUM(GREATEST(0, EXTRACT(EPOCH FROM (
            LEAST(ea.assigned_to, p_date_to) - GREATEST(ea.assigned_from, p_date_from)
        )) / 3600.0)) FILTER (WHERE ea.id IS NOT NULL), 0), 2)::NUMERIC(10,2),
        ROUND(COALESCE(SUM(ea.engine_hours_used) FILTER (WHERE ea.id IS NOT NULL), 0), 2)::NUMERIC(10,2),
        ROUND(LEAST(100.00, (COALESCE(SUM(GREATEST(0, EXTRACT(EPOCH FROM (
            LEAST(ea.assigned_to, p_date_to) - GREATEST(ea.assigned_from, p_date_from)
        )) / 3600.0)) FILTER (WHERE ea.id IS NOT NULL), 0) / v_period_hours) * 100.0), 2)::NUMERIC(6,2)
      FROM equipment eq
      JOIN equipment_type et ON et.id = eq.equipment_type_id
      LEFT JOIN equipment_assignment ea
        ON ea.equipment_id = eq.id
       AND tstzrange(ea.assigned_from, ea.assigned_to, '[)') && tstzrange(p_date_from, p_date_to, '[)')
     GROUP BY eq.id, eq.inventory_number, et.name
     ORDER BY utilization_pct DESC, eq.id ASC;
END;
$$;
```

Для 3 процедур із вихідним параметром та параметрами зі значеннями за замовчуванням (sp_schedule_turnaround, sp_create_service_order_with_resources, sp_register_delay_incident) використано модифікатор INOUT ... DEFAULT NULL замість OUT, оскільки PostgreSQL 16 забороняє оголошувати OUT-параметри після параметрів із DEFAULT. Таке рішення повністю зберігає позиційний та іменований виклики CALL.

Результати виконання функцій і наскрізного сценарію процедур (перевірено у відкатуваній транзакції BEGIN ... ROLLBACK, повні таблиці див. у додатку Б):
1. fn_get_active_tariff: для заданої послуги й категорії повернула 1 чинний тариф (tariff_id = 15, unit_price = 112.84 USD, valid_from = 2026-01-01).
2. fn_find_available_stands: повернула 28 вільних і габаритно сумісних стоянок у заданому вікні.
3. fn_calculate_turnaround_cost: для перших 10 візитів повернула коректні суми обслуговування від 356.25 USD (AF115) до 3738.47 USD (OS118).
4. fn_get_expiring_permits_and_inspections(30): виявила 123 об’єкти з простроченими або близькими до завершення допусками/повірками (зокрема GSE-02-058 з -163 днями та EMP-0028 із +23 днями).
5. fn_airline_delay_stats: повернула 24 згруповані записи за кодами затримок IATA.
6. fn_equipment_utilization_rate('2026-11-01', '2026-11-15'): повернула 60 одиниць техніки (від 1.44% / 4.85 год у GSE-03-051 до строго 0.00% і 0.00 год для 6 неробочих одиниць GSE-07-055 .. GSE-05-060).
7. Наскрізний бізнес-сценарій із 5 процедур: sp_schedule_turnaround повернула p_turnaround_id = 6003; sp_create_service_order_with_resources створила наряд p_service_order_id = 30801 із бригадою та спецтехнікою; sp_complete_service_order перевела наряд у Completed із напрацюванням 0.45 мотогодин; sp_register_delay_incident зафіксувала інцидент p_incident_id = 1802 з автопідстановкою responsible_party = Airline; sp_generate_invoice_for_contract сформувала рахунок p_invoice_id = 401 на 97 невиставлених нарядів сумою 46 226.29 USD. Після ROLLBACK у таблиці flight_turnaround лишилося рівно 6000 рядків.

## 7.3 Тригери

Складні міжтабличні бізнес-правила, які неможливо виразити стандартними обмеженнями CHECK чи EXCLUDE, реалізовано у скрипті sql/04_triggers.sql у вигляді 9 тригерів на базі 8 тригерних функцій. Усі тригерні функції оголошено з параметрами SECURITY DEFINER SET search_path = public, pg_temp, щоб забезпечити їх коректну роботу при виклику ролями з обмеженими привілеями (handling_dispatcher, ramp_supervisor, billing_manager) без ризику підміни схеми пошуку. Реєстр тригерів наведено в таблиці 7.2.

Таблиця 7.2 – Реалізовані тригери бази даних

| № | Назва тригера | Тригерна функція | Таблиця | Подія та рівень | Бізнес-правила |
|---|---|---|---|---|---|
| 1 | trg_check_stand_compatibility | fn_trg_check_stand_compatibility() | flight_turnaround | BEFORE INSERT OR UPDATE, ROW | БП-3, БП-5 |
| 2 | trg_check_service_order_dispatcher | fn_trg_check_document_author_role('Dispatcher') | service_order | BEFORE INSERT OR UPDATE, ROW | БП-6, БП-7 |
| 3 | trg_check_inspection_author | fn_trg_check_document_author_role('GSEInspector') | equipment_inspection | BEFORE INSERT OR UPDATE, ROW | БП-7, БП-12 |
| 4 | trg_validate_invoice_contract | fn_trg_validate_invoice_contract() | invoice | BEFORE INSERT OR UPDATE, ROW | БП-7, БП-16 |
| 5 | trg_check_employee_role_and_permit | fn_trg_check_employee_role_and_permit() | crew_assignment | BEFORE INSERT OR UPDATE, ROW | БП-8 |
| 6 | trg_check_equipment_readiness | fn_trg_check_equipment_readiness() | equipment_assignment | BEFORE INSERT OR UPDATE, ROW | БП-8, БП-10 |
| 7 | trg_check_delay_order_consistency | fn_trg_check_delay_order_consistency() | delay_incident | BEFORE INSERT OR UPDATE, ROW | БП-14, БП-15 |
| 8 | trg_validate_invoice_line | fn_trg_validate_invoice_line() | invoice_line | BEFORE INSERT OR UPDATE, ROW | БП-17, БП-18 |
| 9 | trg_recalc_invoice_total | fn_trg_recalc_invoice_total() | invoice_line | AFTER INSERT OR UPDATE OR DELETE, ROW | БП-16 |

Під час проєктування тригерів забезпечено повну сумісність із обома порядками розгортання бази даних (як 03_import_data → 04_triggers, так і 04_triggers → 03_import_data). По-перше, перевірку штатної ролі автора документа (Dispatcher, GSEInspector, BillingManager, реєстратор затримки) обмежено операцією INSERT або зміною відповідного зовнішнього ключа (IS DISTINCT FROM), щоб подальше звільнення працівника не блокувало оновлення оперативних статусів документів. По-друге, у trg_validate_invoice_contract розмежовано правила для нових рахунків (Draft, Issued вимагають статусу договору Active) та історичних рахунків 2024–2025 років (Paid, Overdue, Cancelled допускають договори у статусі Expired або Terminated у межах valid_from..valid_to). По-третє, у trg_check_stand_compatibility сумісність і доступність стоянки перевіряється лише при NEW.stand_id IS NOT NULL AND NEW.status <> 'Cancelled', що дозволяє безперешкодно скасовувати візит, навіть якщо стоянку переведено в ремонт.

Окрім того, бізнес-правило БП-8 реалізовано симетрично в обох тригерах призначень (trg_check_employee_role_and_permit і trg_check_equipment_readiness), оскільки у реальному процесі персонал може призначатися на наряд як до, так і після резервування спецтехніки. Нижче наведено ключові фрагменти тригерів перевірки сумісності стоянки та автоматичного перерахунку підсумкової суми рахунку.

```sql
-- Фрагмент fn_trg_check_stand_compatibility() (БП-3, БП-5)
IF (NEW.scheduled_departure - NEW.scheduled_arrival) < make_interval(mins => v_min_turnaround_min) THEN
    RAISE EXCEPTION
        '[БП-5] Плановий час розвороту (% -> %) менший за нормативний мінімум % хв для категорії ПС %.',
        NEW.scheduled_arrival, NEW.scheduled_departure, v_min_turnaround_min, v_aircraft_wingspan;
END IF;

IF NEW.stand_id IS NOT NULL AND NEW.status <> 'Cancelled' THEN
    SELECT s.max_wingspan_category, s.status, s.stand_number
      INTO v_stand_wingspan, v_stand_status, v_stand_number
      FROM stand s WHERE s.id = NEW.stand_id;
    IF v_stand_status IN ('Maintenance', 'Closed') THEN
        RAISE EXCEPTION '[БП-3] Стоянка % (id=%) недоступна, статус: %.', v_stand_number, NEW.stand_id, v_stand_status;
    END IF;
    IF array_position(v_wingspan_order, v_aircraft_wingspan) > array_position(v_wingspan_order, v_stand_wingspan) THEN
        RAISE EXCEPTION '[БП-3] Категорія розмаху крила ПС (%) перевищує категорію стоянки % (%).',
            v_aircraft_wingspan, v_stand_number, v_stand_wingspan;
    END IF;
END IF;

-- Фрагмент fn_trg_recalc_invoice_total() (БП-16)
IF TG_OP IN ('INSERT', 'UPDATE') THEN
    UPDATE invoice i
       SET total_amount = COALESCE((SELECT SUM(il.line_amount) FROM invoice_line il WHERE il.invoice_id = NEW.invoice_id), 0.00)
     WHERE i.id = NEW.invoice_id;
END IF;
IF TG_OP = 'DELETE' OR (TG_OP = 'UPDATE' AND OLD.invoice_id IS DISTINCT FROM NEW.invoice_id) THEN
    UPDATE invoice i
       SET total_amount = COALESCE((SELECT SUM(il.line_amount) FROM invoice_line il WHERE il.invoice_id = OLD.invoice_id), 0.00)
     WHERE i.id = OLD.invoice_id;
END IF;
```

Усі 9 тригерів успішно пройшли функціональне тестування у відкатуваних транзакціях: спроби розмістити ПС категорії E на стоянку C або на стоянку у статусі Maintenance генерували виняток [БП-3], розворот тривалістю менше норми – [БП-5], призначення наряду на скасований візит – [БП-6], підпис документа без профільної ролі – [БП-7], залучення працівника з допуском L1_RAMP до техніки L4_FUEL_DEICE або з простроченим допуском – [БП-8], резервування техніки без чинного акта Passed – [БП-10], прив’язка затримки до наряду іншого візиту – [БП-15], білінг наряду зі статусом Planned – [БП-17] і змішування нарядів іншої авіакомпанії – [БП-18]. Вставка, зміна або видалення рядка invoice_line негайно оновлювали поле invoice.total_amount.

## 7.4 Представлення та матеріалізоване представлення

Для спрощення роботи клієнтських модулів та розмежування доступу до агрегованих даних у скрипті sql/06_views.sql створено 3 віртуальні представлення (VIEW) та 1 матеріалізоване представлення (MATERIALIZED VIEW ... WITH DATA). Доступ за замовчуванням для PUBLIC повністю скасовано, а право SELECT розподілено відповідно до матриці безпеки з таблиці 7.3.

Таблиця 7.3 – Представлення бази даних та їх рольовий доступ

| № | Назва представлення | Тип | Кількість рядків | Призначення | Ролі з правом SELECT |
|---|---|---|---|---|---|
| 1 | vw_active_turnaround_board | VIEW | 1422 | Оперативне табло планових, активних і завершених візитів ПС із лічильниками нарядів | Усі 5 ролей |
| 2 | vw_gse_compliance_status | VIEW | 60 | Технічний стан спецтехніки GSE за останнім актом повірки (Compliant, ExpiringSoon, Expired, NoInspection) | db_admin, handling_dispatcher, ramp_supervisor, analytics_viewer (без billing_manager) |
| 3 | vw_airline_billing_summary | VIEW | 24 | Зведена фінансова відомість за договорами SGHA (виставлено, сплачено, відкритий залишок, прострочено) | db_admin, billing_manager, analytics_viewer (без handling_dispatcher, ramp_supervisor) |
| 4 | mv_delay_analytics_summary | MATERIALIZED VIEW | 1726 | Помісячна аналітика затримок за авіакомпаніями, терміналами та кодами IATA без кадрових даних | Усі 5 ролей |

Принципово важливим аспектом безпеки є виключення доступу ролі billing_manager до представлення vw_gse_compliance_status (оскільки воно читає журнал equipment_inspection) та виключення доступу операційних ролей handling_dispatcher і ramp_supervisor до фінансового представлення vw_airline_billing_summary. Матеріалізоване представлення mv_delay_analytics_summary не містить жодних персональних полів таблиці employee, тому безпечно надається для читання аналітику analytics_viewer. Нижче наведено SQL-визначення представлення vw_gse_compliance_status і матеріалізованого представлення mv_delay_analytics_summary.

```sql
CREATE OR REPLACE VIEW vw_gse_compliance_status AS
WITH latest_inspection AS (
    SELECT DISTINCT ON (ei.equipment_id)
        ei.equipment_id, ei.id AS inspection_id, ei.inspection_date, ei.valid_until, ei.result AS last_result
      FROM equipment_inspection ei
     ORDER BY ei.equipment_id, ei.valid_until DESC, ei.inspection_date DESC, ei.id DESC
)
SELECT
    eq.id AS equipment_id, eq.inventory_number, et.name AS equipment_type_name,
    et.required_permit_category, eq.model, eq.manufacture_year, eq.status AS equipment_status,
    li.inspection_id AS last_inspection_id, li.inspection_date AS last_inspection_date,
    li.valid_until AS inspection_valid_until, li.last_result AS last_inspection_result,
    CASE
        WHEN li.inspection_id IS NULL THEN 'NoInspection'
        WHEN li.last_result = 'Failed' OR li.valid_until < CURRENT_DATE THEN 'Expired'
        WHEN li.valid_until <= CURRENT_DATE + 30 THEN 'ExpiringSoon'
        ELSE 'Compliant'
    END::VARCHAR(20) AS compliance_status
  FROM equipment eq
  JOIN equipment_type et ON et.id = eq.equipment_type_id
  LEFT JOIN latest_inspection li ON li.equipment_id = eq.id
 ORDER BY eq.inventory_number ASC;

CREATE MATERIALIZED VIEW mv_delay_analytics_summary AS
SELECT
    date_trunc('month', di.reported_at AT TIME ZONE 'UTC')::DATE AS delay_month,
    al.iata_code AS airline_iata, al.name AS airline_name,
    COALESCE(t.code, 'UNASSIGNED') AS terminal_code,
    dc.iata_code AS delay_code, dc.name AS delay_reason, di.responsible_party,
    COUNT(*)::BIGINT AS incidents_count, SUM(di.delay_minutes)::BIGINT AS total_delay_minutes,
    ROUND(AVG(di.delay_minutes), 2)::NUMERIC(10,2) AS avg_delay_minutes
  FROM delay_incident di
  JOIN delay_code dc ON dc.id = di.delay_code_id
  JOIN flight_turnaround ft ON ft.id = di.turnaround_id
  JOIN aircraft a ON a.id = ft.aircraft_id
  JOIN airline al ON al.id = a.airline_id
  LEFT JOIN stand s ON s.id = ft.stand_id
  LEFT JOIN terminal t ON t.id = s.terminal_id
 GROUP BY date_trunc('month', di.reported_at AT TIME ZONE 'UTC')::DATE,
          al.iata_code, al.name, COALESCE(t.code, 'UNASSIGNED'), dc.iata_code, dc.name, di.responsible_party
 ORDER BY delay_month DESC, total_delay_minutes DESC, airline_iata ASC
WITH DATA;
```

На еталонному наборі даних усі 4 представлення повертають непусті результати: vw_active_turnaround_board містить 1422 записи (зокрема візит 1 TK103/TK104 із 5 виконаними нарядами з 5); vw_gse_compliance_status містить 60 одиниць техніки (із точним поділом на Compliant, ExpiringSoon та Expired); vw_airline_billing_summary містить 24 договори (наприклад, для SGHA-2026-01017 Ryanair зафіксовано 10 рахунків на суму 447 866.24 USD, з яких сплачено 370 904.50 USD); mv_delay_analytics_summary містить 1726 агрегованих рядків. Повні вибірки представлено у додатку Б.

## 7.5 Індекси та оптимізація виконання запитів

На початковому етапі розгортання бази даних (sql/01_schema.sql) автоматично створюються лише 49 системних індексів, що обслуговують первинні ключі (PK), унікальні обмеження (UNIQUE) та інтервальні обмеження виключення (EXCLUDE USING gist). Зовнішні ключі та фільтровані часові й статусні стовпці у PostgreSQL 16 не індексуються автоматично [4], [12]. Для усунення повного послідовного сканування (Seq Scan) таблиць обсягом від 6 000 до 39 595 рядків у скрипті sql/08_indexes_optimization.sql спроєктовано 9 цільових вторинних індексів різних типів (часткові покривні з предикатом WHERE та клаузою INCLUDE, складені покривні, покривні індекси зовнішніх ключів і функціональний покривний індекс). Їх характеристики зведено в таблиці 7.4.

Таблиця 7.4 – Створені вторинні індекси оптимізації

| № | Назва індексу | Таблиця | Тип індексу | Ключові та INCLUDE-стовпці / умова | Цільові запити |
|---|---|---|---|---|---|
| 1 | idx_service_order_active_turnaround | service_order | Частковий покривний B-Tree | (planned_start) INCLUDE (turnaround_id, service_type_id, status, quantity) WHERE status IN ('Planned','Assigned','InProgress') | Q04 (Benchmark #1) |
| 2 | idx_service_order_completed_cover | service_order | Частковий складений покривний B-Tree | (planned_start, service_type_id) INCLUDE (turnaround_id, quantity) WHERE status = 'Completed' | Q06, Q14 |
| 3 | idx_service_order_turnaround_id | service_order | FK-покривний B-Tree | (turnaround_id) INCLUDE (service_type_id, status, quantity) | Q03 (Benchmark #5), Q19, vw_active_turnaround_board |
| 4 | idx_flight_turnaround_sched_arr | flight_turnaround | Складений покривний B-Tree | (scheduled_arrival, status) INCLUDE (aircraft_id, stand_id, flight_category) | Q03 (Benchmark #5) |
| 5 | idx_flight_turnaround_aircraft_id | flight_turnaround | FK складений B-Tree | (aircraft_id, scheduled_arrival DESC) | Q01, Q05, Q10 |
| 6 | idx_crew_assignment_started_at | crew_assignment | Складений покривний B-Tree | (started_at, employee_id) INCLUDE (service_order_id, finished_at) | Q08 (Benchmark #2), Q07 |
| 7 | idx_equipment_assignment_from_equip | equipment_assignment | Складений покривний B-Tree | (assigned_from, equipment_id) INCLUDE (service_order_id, engine_hours_used) | Q11 (Benchmark #3), fn_equipment_utilization_rate |
| 8 | idx_invoice_line_invoice_id_cover | invoice_line | FK-покривний B-Tree | (invoice_id) INCLUDE (service_order_id, tariff_id, line_amount) | Q16 (Benchmark #4), Q20, vw_airline_billing_summary |
| 9 | idx_delay_incident_reported_utc_code | delay_incident | Функціональний покривний B-Tree | (((reported_at AT TIME ZONE 'UTC')::DATE), delay_code_id) INCLUDE (turnaround_id, delay_minutes, responsible_party) | Q18, fn_airline_delay_stats |

Методика об’єктивного вимірювання «До / Після» (скрипт scripts/benchmark_optimization.py):
1. На етапі «До» видаляються всі 9 вторинних індексів (залишаються лише 49 базових індексів схеми) і виконується VACUUM ANALYZE; у режимі autocommit, щоб актуалізувати статистику планувальника та карту видимості (Visibility Map).
2. На етапі «Після» виконується sql/08_indexes_optimization.sql під власником таблиць postgres (разом 58 індексів у pg_indexes) і повторний VACUUM ANALYZE; – це забезпечує коректне використання Index Only Scan із Heap Fetches: 0.
3. Для кожного з 5 селективних контрольних запитів (Q04, Q08, Q11, Q16, Q03; селективність 0.3% – 2.0% рядків) виконується 1 прогрівочний запуск і 3 вимірювальні запуски EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) без штучного вимкнення enable_seqscan, після чого фіксується медіанне значення Execution Time (мс) та сумарне число прочитаних/зчитаних із кешу блоків (Shared Hit + Shared Read).

Зведені результати замірів наведено в таблиці 7.5.

Таблиця 7.5 – Порівняння продуктивності запитів до та після індексної оптимізації

| Запит | Основне сканування (До) | Основне сканування (Після) | Час До, мс | Час Після, мс | Прискорення | Буфери До | Буфери Після | Зменшення I/O |
|---|---|---|---|---|---|---|---|---|
| Q04 | Seq Scan (flight_turnaround, service_order) | Index Scan (idx_service_order_active_turnaround on service_order) | 3.459 | 1.814 | 1.91x | 558 | 142 | 74.5% |
| Q08 | Seq Scan (service_order, crew_assignment) | Index Only Scan (idx_crew_assignment_started_at on crew_assignment) | 5.324 | 3.764 | 1.41x | 862 | 492 | 42.9% |
| Q11 | Seq Scan (equipment_assignment, equipment) | Index Only Scan (idx_equipment_assignment_from_equip on equipment_assignment) | 1.406 | 0.493 | 2.85x | 235 | 16 | 93.2% |
| Q16 | Seq Scan (invoice_line, invoice) | Index Only Scan (idx_invoice_line_invoice_id_cover on invoice_line) | 2.875 | 0.415 | 6.93x | 476 | 213 | 55.2% |
| Q03 | Seq Scan (service_order, flight_turnaround) | Index Scan (idx_flight_turnaround_sched_arr), Index Scan (idx_service_order_turnaround_id) | 4.978 | 0.373 | 13.35x | 557 | 65 | 88.3% |

Як випливає з таблиці 7.5, застосування цільових покривних індексів забезпечило прискорення від 1.41x до 13.35x і скорочення звернень до блоків пам’яті на 42.9% – 93.2%. Найбільший приріст швидкодії (13.35x) зафіксовано в запиті Q03 завдяки одночасній заміні двох дорогих операцій Seq Scan (на таблицях flight_turnaround та service_order) на складений індексний доступ Index Scan, а в запитах Q08, Q11 та Q16 планувальник PostgreSQL 16 реалізував Index Only Scan із нульовими зверненнями до heap-сторінок (Heap Fetches: 0).

Нижче наведено показові фрагменти планів EXPLAIN (ANALYZE, BUFFERS) для найефективніших переходів (Q11 та Q03); повні тексти планів усіх 5 запитів розміщено у додатку Б.

```text
-- Q11 ДО оптимізації (Seq Scan, 235 shared buffers, 1.369 мс)
-> Seq Scan on equipment_assignment ea  (cost=0.00..583.14 rows=304 width=21) (actual time=0.786..0.944 rows=308 loops=1)
      Filter: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamptz) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamptz))
      Rows Removed by Filter: 23635
      Buffers: shared hit=224

-- Q11 ПІСЛЯ оптимізації (Index Only Scan, 16 shared buffers, 0.490 мс)
-> Index Only Scan using idx_equipment_assignment_from_equip on equipment_assignment ea  (cost=0.29..14.37 rows=304 width=21) (actual time=0.026..0.059 rows=308 loops=1)
      Index Cond: ((assigned_from >= '2026-11-01 00:00:00+00'::timestamptz) AND (assigned_from < '2026-11-15 00:00:00+00'::timestamptz))
      Heap Fetches: 0
      Buffers: shared hit=5
```

```text
-- Q03 ДО оптимізації (два Seq Scan, 557 shared buffers, 4.953 мс)
-> Seq Scan on service_order so  (cost=0.00..841.98 rows=28134 width=38) (actual time=0.006..2.917 rows=28121 loops=1)
      Filter: ((status)::text <> 'Cancelled'::text)
      Rows Removed by Filter: 2677
      Buffers: shared hit=457
-> Seq Scan on flight_turnaround ft  (cost=0.00..196.00 rows=23 width=42) (actual time=0.281..0.339 rows=17 loops=1)
      Rows Removed by Filter: 5983
      Buffers: shared hit=91

-- Q03 ПІСЛЯ оптимізації (подвійний Index Scan, 65 shared buffers, 0.389 мс)
-> Index Scan using idx_flight_turnaround_sched_arr on flight_turnaround ft  (cost=0.28..45.57 rows=23 width=42) (actual time=0.029..0.033 rows=17 loops=1)
      Index Cond: ((scheduled_arrival >= '2026-10-10 00:00:00+00'::timestamptz) AND (scheduled_arrival < '2026-10-15 00:00:00+00'::timestamptz))
      Buffers: shared hit=3
-> Index Scan using idx_service_order_turnaround_id on service_order so  (cost=0.29..8.25 rows=5 width=38) (actual time=0.002..0.002 rows=5 loops=17)
      Index Cond: (turnaround_id = ft.id)
      Buffers: shared hit=53
```

## 7.6 Тестування працездатності бази даних

Для забезпечення повної відтворюваності проєкту створено інтеграційний bash-конвеєр scripts/run_full_pipeline.sh, який із чистого стану розгортає схему 01_schema.sql, рольову модель 02_roles_and_grants.sql, генерує та імпортує 126 534 рядки (03_import_data.sql), розгортає серверну логіку (04_triggers.sql, 05_functions_procedures.sql, 06_views.sql), оновлює матеріалізоване представлення, виконує послідовно всі три набори автоматизованих тестів (unittest), застосовує 9 вторинних індексів, виконує бенчмарк EXPLAIN (ANALYZE, BUFFERS) і знімає фінальні результати. Підсумкові результати тестування наведено в таблиці 7.6.

Таблиця 7.6 – Результати автоматизованого тестування бази даних

| № | Набір тестів (файл) | Фази | Область перевірки | Кількість тестів | Результат |
|---|---|---|---|---|---|
| 1 | tests/test_phases_2_5.py | Фази 2–5 | Контейнер PostgreSQL 16, btree_gist, ідемпотентність DDL, 24 таблиці, 30 FK, 25 послідовностей, CHECK/UNIQUE/EXCLUDE, ON DELETE RESTRICT/CASCADE, 5 ролей і матриця GRANT/REVOKE | 29 | 29/29 PASS |
| 2 | tests/test_phases_6_7.py | Фази 6–7 | Детермінований генератор даних (seed=2026), ідемпотентність 03_import_data.sql, обидва порядки накатування (03→04 та 04→03), 9 тригерів, 6 функцій, 5 процедур, 4 представлення та GRANT EXECUTE/SELECT | 13 | 13/13 PASS |
| 3 | tests/test_phases_8_9.py | Фази 8–9 | Регресія P2-правок та P0-фіксу fn_equipment_utilization_rate, валідація 22 запитів Q01–Q22 (непустота та ролі), 58 індексів у pg_indexes, звіт benchmark_optimization, знімок query_results_snapshot та цілісність 126 534 рядків | 7 | 7/7 PASS |
| Разом | Повний конвеєр | Фази 2–9 | Комплексна перевірка працездатності та безпеки БД | 49 | 49/49 PASS |

### Висновки до розділу 7

У сьомому розділі розроблено та всебічно протестовано прикладний і серверний рівень роботи з базою даних у PostgreSQL 16. Створено 22 аналітичні запити Q01–Q22, що охоплюють усі ключові бізнес-процеси аеропортового наземного обслуговування та використовують 7 типів підзапитів, CTE і віконні функції. Реалізовано 6 збережених функцій, 5 транзакційних процедур, 9 тригерів на базі 8 функцій SECURITY DEFINER та 4 представлення (3 віртуальних і 1 матеріалізоване) із жорстким рольовим розмежуванням прав EXECUTE і SELECT. Спроєктовано та верифіковано 9 цільових вторинних індексів, які прискорили контрольні селективні запити в 1.41 – 13.35 раза при скороченні операцій читання блоків пам’яті на 42.9% – 93.2%. Повна працездатність бази даних підтверджена успішним проходженням наскрізного конвеєра розгортання та усіх 49 автоматизованих тестів (49/49 PASS).
