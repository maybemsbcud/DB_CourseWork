-- =============================================================================
-- Файл: sql/07_queries.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: 22 аналітичні, операційні та фінансові SELECT-запити (Q01–Q22)
--              із трасуванням бізнес-правил БП-1–БП-19 та 7 типами підзапитів.
-- =============================================================================

-- Q01 | Призначення: Реєстр активних договорів SGHA та флоту авіакомпаній | Бізнес-правила: БП-1, БП-2 | Опис: Перелік активних у 2026 році договорів наземного обслуговування із кількістю бортів у флоті перевізника та залишком днів дії контракту.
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

-- Q02 | Призначення: Завантаженість місць стоянок за терміналами та типами | Бізнес-правила: БП-3, БП-4 | Опис: Статистика обслуговування візитів ПС по кожній стоянці з розподілом на завершені, активні/заплановані та скасовані розвороти.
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

-- Q03 | Призначення: План і статус виконання нарядів по рейсах у 5-денному вікні | Бізнес-правила: БП-4, БП-5, БП-6 | Опис: Оперативна вибірка нескасованих нарядів на обслуговування візитів ПС у вікні 10–15 жовтня 2026 року (Benchmark #5).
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

-- Q04 | Призначення: Оперативна черга активних і планових нарядів (10–13 грудня 2026) | Бізнес-правила: БП-6 | Опис: Вузька селективна вибірка нарядів у статусах Planned, Assigned, InProgress на найближчі 72 години із прив'язкою до стоянки та борту (Benchmark #1).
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

-- Q05 | Призначення: Борти з перевищенням планового розвороту та зафіксованими затримками | Бізнес-правила: БП-5, БП-14 | Опис: Перелік повітряних суден, які мали фактичне перевищення планового вильоту за наявності хоча б одного інциденту затримки (підзапит EXISTS).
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

-- Q06 | Призначення: Агрегований пул виконаних, але ще не білінгованих нарядів | Бізнес-правила: БП-17, БП-18 | Опис: Виявлення нарядів у статусі Completed за жовтень–грудень 2026 року, які ще не включені до жодної позиції рахунку-фактури (підзапит NOT EXISTS).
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

-- Q07 | Призначення: Працівники з навантаженням вище середнього за посадою | Бізнес-правила: БП-7, БП-8, БП-9 | Опис: Перелік перонного персоналу, чия кількість призначень у IV кварталі 2026 року перевищує середній показник по відповідній посаді (корельований підзапит у HAVING).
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

-- Q08 | Призначення: Тижневий табель залучення перонних працівників (01–08 листопада 2026) | Бізнес-правила: БП-8, БП-9 | Опис: Кількість відпрацьованих нарядів та сумарна тривалість змін працівників за перший тиждень листопада 2026 року (Benchmark #2).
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

-- Q09 | Призначення: Напрацювання спецтехніки GSE у порівнянні із середнім по типу | Бізнес-правила: БП-10, БП-11 | Опис: Мотогодини кожної справної одиниці наземної техніки та відхилення від середнього напрацювання для відповідного типу обладнання (скалярний підзапит у SELECT).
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

-- Q10 | Призначення: Рейтинг авіакомпаній за перевищенням норми часу розвороту | Бізнес-правила: БП-5 | Опис: Порівняння середньої фактичної тривалості розвороту ПС із нормативним мінімумом для типу ПС по кожній авіакомпанії (підзапит у FROM).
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

-- Q11 | Призначення: Завантаження спецтехніки GSE за два тижні листопада 2026 | Бізнес-правила: БП-10, БП-11 | Опис: Сумарні призначення та напрацьовані мотогодини спецтехніки у вікні 01–15 листопада 2026 року в розрізі одиниць і типів GSE (Benchmark #3).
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

-- Q12 | Призначення: Інспектори, що виконували повірку спецтехніки підвищеної небезпеки | Бізнес-правила: БП-7, БП-8, БП-12 | Опис: Звіт щодо сертифікованих інспекторів GSEInspector, які підписували акти огляду тягачів та паливо-обливної техніки (підзапит IN).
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

-- Q13 | Призначення: Послуги для широкофюзеляжних ПС E із тарифом вище всіх послуг Cabin & Catering | Бізнес-правила: БП-13 | Опис: Пошук високовартісних послуг 2026 року для категорії ПС E, чинна ціна яких перевищує всі тарифи категорії Cabin & Catering (підзапит > ALL).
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

-- Q14 | Призначення: Топ-3 найдохідніші послуги в кожній категорії за 2024–2026 роки | Бізнес-правила: БП-6, БП-17 | Опис: Ранжування видів наземних послуг за фактичною виставленою виручкою в межах кожної категорії з використанням CTE та RANK().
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

-- Q15 | Призначення: Аудит повірок і виявлення проблемної спецтехніки GSE | Бізнес-правила: БП-10, БП-12 | Опис: Зведення пройдених і непройдених оглядів по одиницях GSE з відбором техніки у непрацездатному статусі або з проваленими/відсутніми актуальними повірками.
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

-- Q16 | Призначення: Деталізований реєстр позицій рахунків Lufthansa (LH) за жовтень 2026 | Бізнес-правила: БП-16, БП-17, БП-18, БП-19 | Опис: Вибірка позицій рахунків-фактур авіакомпанії LH за жовтень 2026 року із прив'язкою до договору, наряду та виду послуги (Benchmark #4).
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

-- Q17 | Призначення: Помісячна виручка аеропорту з наростаючим підсумком (2024–2026) | Бізнес-правила: БП-2, БП-16 | Опис: Динаміка місячних виставлених сум за договорами SGHA із розрахунком кумулятивної виручки через віконну функцію SUM() OVER.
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

-- Q18 | Призначення: Рейтинг авіакомпаній за затримками з вини хендлера (GroundHandler) | Бізнес-правила: БП-14, БП-15 | Опис: Ранжування перевізників за хвилинами затримок із відповідальною стороною GroundHandler та часткою у загальних затримках хендлера.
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

-- Q19 | Призначення: Вплив видів наземних нарядів на затримки рейсів | Бізнес-правила: БП-14, БП-15 | Опис: Аналіз зв'язку між проблемними нарядами конкретних послуг та тривалістю зафіксованих затримок рейсів (мінімум 5 інцидентів).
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

-- Q20 | Призначення: Фінансовий аудит дебіторських рахунків (Issued/Overdue) та звірка сум | Бізнес-правила: БП-16, БП-17, БП-19 | Опис: Перевірка відповідності invoice.total_amount сумі рядків invoice_line для відкритих та прострочених рахунків із зазначенням автора білінгу.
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

-- Q21 | Призначення: Динаміка тарифної сітки 2024–2026 для середньомагістральних ПС (C) | Бізнес-правила: БП-13 | Опис: Порівняння тарифів сусідніх років для категорії розмаху крила C із розрахунком відсоткової зміни ціни за допомогою віконної функції LAG().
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

-- Q22 | Призначення: Верифікація ієрархії перонних допусків бригад і спецтехніки | Бізнес-правила: БП-8, БП-10 | Опис: Контроль достатності категорії допуску виконавця відносно вимог закріпленої спецтехніки на останніх 50 виконаних нарядах листопада–грудня 2026 року.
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
