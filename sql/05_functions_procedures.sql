-- =============================================================================
-- Файл: sql/05_functions_procedures.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: Ідемпотентне створення 11 серверних програмних об'єктів
--              (6 функцій + 5 процедур), коментарі з трасуванням БП-1–БП-19,
--              закриття PUBLIC та налаштування матриці GRANT EXECUTE.
-- =============================================================================

-- =============================================================================
-- ЧАСТИНА 1. ЗБЕРЕЖЕНІ ФУНКЦІЇ (6 ОБ'ЄКТІВ)
-- =============================================================================

-- 1. Пошук чинного тарифу на послугу для категорії розмаху крила ПС на задану дату (БП-13)
CREATE OR REPLACE FUNCTION fn_get_active_tariff(
    p_service_type_id   BIGINT,
    p_wingspan_category VARCHAR,
    p_on_date           DATE DEFAULT CURRENT_DATE
)
RETURNS TABLE (
    tariff_id  BIGINT,
    unit_price NUMERIC(12,2),
    currency   VARCHAR(3),
    valid_from DATE,
    valid_to   DATE
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT
        st.id         AS tariff_id,
        st.unit_price AS unit_price,
        st.currency   AS currency,
        st.valid_from AS valid_from,
        st.valid_to   AS valid_to
      FROM service_tariff st
     WHERE st.service_type_id = p_service_type_id
       AND st.wingspan_category = p_wingspan_category
       AND st.valid_from <= p_on_date
       AND (st.valid_to IS NULL OR st.valid_to >= p_on_date)
     ORDER BY st.valid_from DESC
     LIMIT 1;
$$;

COMMENT ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) IS
    'Пошук актуального тарифу послуги для категорії розмаху крила ПС на вказану дату (БП-13)';

-- 2. Підбір сумісних і вільних у заданому часовому вікні стоянок для конкретного борту ПС (БП-3, БП-4)
CREATE OR REPLACE FUNCTION fn_find_available_stands(
    p_aircraft_id BIGINT,
    p_start_ts    TIMESTAMPTZ,
    p_end_ts      TIMESTAMPTZ
)
RETURNS TABLE (
    stand_id              BIGINT,
    stand_number          VARCHAR(15),
    terminal_code         VARCHAR(10),
    stand_type_name       VARCHAR(60),
    max_wingspan_category VARCHAR(1),
    has_fixed_power       BOOLEAN,
    has_fuel_hydrant      BOOLEAN
)
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
AS $$
DECLARE
    v_aircraft_wingspan VARCHAR(1);
    v_wingspan_order    CONSTANT TEXT[] := ARRAY['A', 'B', 'C', 'D', 'E', 'F'];
BEGIN
    IF p_end_ts <= p_start_ts THEN
        RAISE EXCEPTION
            '[БП-4] Час завершення інтервалу (%) має бути пізніше часу початку (%).',
            p_end_ts, p_start_ts;
    END IF;

    SELECT at.wingspan_category
      INTO v_aircraft_wingspan
      FROM aircraft a
      JOIN aircraft_type at ON at.id = a.aircraft_type_id
     WHERE a.id = p_aircraft_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-3] Борт ПС з id=% не знайдено.', p_aircraft_id;
    END IF;

    RETURN QUERY
    SELECT
        s.id                    AS stand_id,
        s.stand_number          AS stand_number,
        t.code                  AS terminal_code,
        st.name                 AS stand_type_name,
        s.max_wingspan_category AS max_wingspan_category,
        s.has_fixed_power       AS has_fixed_power,
        s.has_fuel_hydrant      AS has_fuel_hydrant
      FROM stand s
      JOIN terminal t ON t.id = s.terminal_id
      JOIN stand_type st ON st.id = s.stand_type_id
     WHERE s.status NOT IN ('Maintenance', 'Closed')
       AND array_position(v_wingspan_order, s.max_wingspan_category)
           >= array_position(v_wingspan_order, v_aircraft_wingspan)
       AND NOT EXISTS (
           SELECT 1
             FROM flight_turnaround ft
            WHERE ft.stand_id = s.id
              AND ft.status <> 'Cancelled'
              AND (
                  CASE
                      WHEN ft.actual_arrival IS NOT NULL
                       AND ft.actual_departure IS NOT NULL
                       AND ft.actual_departure > ft.actual_arrival
                          THEN tstzrange(ft.actual_arrival, ft.actual_departure, '[)')
                      ELSE tstzrange(
                          LEAST(ft.scheduled_arrival, COALESCE(ft.actual_arrival, ft.scheduled_arrival)),
                          GREATEST(ft.scheduled_departure, COALESCE(ft.actual_arrival, ft.scheduled_arrival)),
                          '[)'
                      )
                  END
              ) && tstzrange(p_start_ts, p_end_ts, '[)')
       )
     ORDER BY s.max_wingspan_category ASC, s.stand_number ASC;
END;
$$;

COMMENT ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) IS
    'Підбір вільних та габаритно сумісних місць стоянок для ПС у заданому часовому вікні (БП-3, БП-4)';

-- 3. Оцінка/розрахунок сумарної вартості обслуговування візиту ПС за чинними тарифами (БП-13, БП-17)
CREATE OR REPLACE FUNCTION fn_calculate_turnaround_cost(
    p_turnaround_id BIGINT
)
RETURNS NUMERIC(14,2)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT COALESCE(
        SUM(ROUND(so.quantity * t.unit_price, 2)),
        0.00
    )::NUMERIC(14,2)
      FROM service_order so
      JOIN flight_turnaround ft ON ft.id = so.turnaround_id
      JOIN aircraft a ON a.id = ft.aircraft_id
      JOIN aircraft_type at ON at.id = a.aircraft_type_id
      CROSS JOIN LATERAL fn_get_active_tariff(
          so.service_type_id,
          at.wingspan_category,
          COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)
      ) t
     WHERE so.turnaround_id = p_turnaround_id
       AND so.status <> 'Cancelled';
$$;

COMMENT ON FUNCTION fn_calculate_turnaround_cost(BIGINT) IS
    'Розрахунок вартості всіх нескасованих нарядів візиту ПС за версіонованими тарифами (БП-13, БП-17)';

-- 4. Моніторинг прострочених або близьких до завершення перонних допусків та повірок GSE (БП-8, БП-10)
--    SECURITY DEFINER використовується для контрольованого доступу диспетчера та керівника зміни
CREATE OR REPLACE FUNCTION fn_get_expiring_permits_and_inspections(
    p_days_ahead INTEGER DEFAULT 30
)
RETURNS TABLE (
    resource_type  VARCHAR(20),
    resource_id    BIGINT,
    resource_code  VARCHAR(30),
    resource_name  VARCHAR(150),
    expiry_date    DATE,
    days_remaining INTEGER
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    WITH latest_inspection AS (
        SELECT DISTINCT ON (ei.equipment_id)
            ei.equipment_id,
            ei.valid_until,
            ei.result
          FROM equipment_inspection ei
         ORDER BY ei.equipment_id, ei.valid_until DESC, ei.inspection_date DESC, ei.id DESC
    )
    SELECT
        'EmployeePermit'::VARCHAR(20)                      AS resource_type,
        e.id                                               AS resource_id,
        e.personnel_number::VARCHAR(30)                    AS resource_code,
        e.full_name::VARCHAR(150)                          AS resource_name,
        e.permit_valid_until                               AS expiry_date,
        (e.permit_valid_until - CURRENT_DATE)::INTEGER     AS days_remaining
      FROM employee e
     WHERE e.status = 'Active'
       AND e.permit_valid_until IS NOT NULL
       AND e.permit_valid_until <= CURRENT_DATE + p_days_ahead

    UNION ALL

    SELECT
        'GSEInspection'::VARCHAR(20)                       AS resource_type,
        eq.id                                              AS resource_id,
        eq.inventory_number::VARCHAR(30)                   AS resource_code,
        (et.name || ' (' || eq.model || ')')::VARCHAR(150) AS resource_name,
        li.valid_until                                     AS expiry_date,
        (li.valid_until - CURRENT_DATE)::INTEGER           AS days_remaining
      FROM equipment eq
      JOIN equipment_type et ON et.id = eq.equipment_type_id
      JOIN latest_inspection li ON li.equipment_id = eq.id
     WHERE eq.status <> 'Retired'
       AND (li.valid_until <= CURRENT_DATE + p_days_ahead OR li.result = 'Failed')

     ORDER BY days_remaining ASC, resource_type ASC, resource_id ASC;
$$;

COMMENT ON FUNCTION fn_get_expiring_permits_and_inspections(INTEGER) IS
    'Звіт щодо перонних допусків працівників і повірок спецтехніки, що закінчуються або прострочені (БП-8, БП-10)';

-- 5. Статистика затримок рейсів за кодами IATA та відповідальними сторонами (БП-14)
CREATE OR REPLACE FUNCTION fn_airline_delay_stats(
    p_airline_id BIGINT DEFAULT NULL,
    p_date_from  DATE DEFAULT DATE '2024-01-01',
    p_date_to    DATE DEFAULT CURRENT_DATE
)
RETURNS TABLE (
    iata_delay_code     VARCHAR(4),
    delay_reason        VARCHAR(150),
    responsible_party   VARCHAR(30),
    incidents_count     BIGINT,
    total_delay_minutes BIGINT,
    avg_delay_minutes   NUMERIC(10,2)
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT
        dc.iata_code                              AS iata_delay_code,
        dc.name                                   AS delay_reason,
        di.responsible_party                      AS responsible_party,
        COUNT(*)::BIGINT                          AS incidents_count,
        SUM(di.delay_minutes)::BIGINT             AS total_delay_minutes,
        ROUND(AVG(di.delay_minutes), 2)::NUMERIC(10,2) AS avg_delay_minutes
      FROM delay_incident di
      JOIN delay_code dc ON dc.id = di.delay_code_id
      JOIN flight_turnaround ft ON ft.id = di.turnaround_id
      JOIN aircraft a ON a.id = ft.aircraft_id
     WHERE (p_airline_id IS NULL OR a.airline_id = p_airline_id)
       AND (di.reported_at AT TIME ZONE 'UTC')::DATE BETWEEN p_date_from AND p_date_to
     GROUP BY dc.iata_code, dc.name, di.responsible_party
     ORDER BY total_delay_minutes DESC, incidents_count DESC, dc.iata_code ASC;
$$;

COMMENT ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) IS
    'Агрегована статистика інцидентів затримок рейсів за кодами IATA та відповідальними сторонами (БП-14)';

-- 6. Розрахунок коефіцієнта завантаження спецтехніки GSE за заданий період (БП-11)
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
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
AS $$
DECLARE
    v_period_hours NUMERIC;
BEGIN
    IF p_date_to <= p_date_from THEN
        RAISE EXCEPTION
            'Дата завершення періоду (%) має перевищувати дату початку (%).',
            p_date_to, p_date_from;
    END IF;

    v_period_hours := EXTRACT(EPOCH FROM (p_date_to - p_date_from)) / 3600.0;

    RETURN QUERY
    SELECT
        eq.id AS equipment_id,
        eq.inventory_number,
        et.name AS equipment_type_name,
        COUNT(ea.id)::BIGINT AS assignments_count,
        ROUND(
            COALESCE(
                SUM(
                    GREATEST(
                        0,
                        EXTRACT(EPOCH FROM (LEAST(ea.assigned_to, p_date_to) - GREATEST(ea.assigned_from, p_date_from))) / 3600.0
                    )
                ) FILTER (WHERE ea.id IS NOT NULL),
                0
            ),
            2
        )::NUMERIC(10,2) AS total_assigned_hours,
        ROUND(COALESCE(SUM(ea.engine_hours_used) FILTER (WHERE ea.id IS NOT NULL), 0), 2)::NUMERIC(10,2) AS total_engine_hours,
        ROUND(
            LEAST(
                100.00,
                (
                    COALESCE(
                        SUM(
                            GREATEST(
                                0,
                                EXTRACT(EPOCH FROM (LEAST(ea.assigned_to, p_date_to) - GREATEST(ea.assigned_from, p_date_from))) / 3600.0
                            )
                        ) FILTER (WHERE ea.id IS NOT NULL),
                        0
                    ) / v_period_hours
                ) * 100.0
            ),
            2
        )::NUMERIC(6,2) AS utilization_pct
      FROM equipment eq
      JOIN equipment_type et ON et.id = eq.equipment_type_id
      LEFT JOIN equipment_assignment ea
        ON ea.equipment_id = eq.id
       AND tstzrange(ea.assigned_from, ea.assigned_to, '[)') && tstzrange(p_date_from, p_date_to, '[)')
     GROUP BY eq.id, eq.inventory_number, et.name
     ORDER BY utilization_pct DESC, eq.id ASC;
END;
$$;

COMMENT ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) IS
    'Розрахунок кількості нарядів, годин зайнятості, мотогодин та % утилізації одиниць GSE за період (БП-11)';

-- =============================================================================
-- ЧАСТИНА 2. ЗБЕРЕЖЕНІ ПРОЦЕДУРИ (5 ОБ'ЄКТІВ)
-- =============================================================================

-- 7. Транзакційне планування візиту ПС з автопідбором першої вільної сумісної стоянки (БП-3, БП-4, БП-5)
--    Примітка: INOUT ... DEFAULT NULL зберігає порядок параметрів за SPEC (PostgreSQL забороняє OUT після DEFAULT)
CREATE OR REPLACE PROCEDURE sp_schedule_turnaround(
    IN    p_aircraft_id         BIGINT,
    IN    p_stand_id            BIGINT,
    IN    p_arrival_flight      VARCHAR,
    IN    p_departure_flight    VARCHAR,
    IN    p_scheduled_arrival   TIMESTAMPTZ,
    IN    p_scheduled_departure TIMESTAMPTZ,
    IN    p_flight_category     VARCHAR DEFAULT 'Scheduled',
    INOUT p_turnaround_id       BIGINT DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_stand_id BIGINT;
BEGIN
    IF p_stand_id IS NULL THEN
        SELECT fas.stand_id
          INTO v_stand_id
          FROM fn_find_available_stands(p_aircraft_id, p_scheduled_arrival, p_scheduled_departure) fas
         LIMIT 1;

        IF v_stand_id IS NULL THEN
            RAISE EXCEPTION
                '[БП-3, БП-4] Не знайдено вільної сумісної стоянки для борту id=% у вікні %..%.',
                p_aircraft_id, p_scheduled_arrival, p_scheduled_departure;
        END IF;
    ELSE
        v_stand_id := p_stand_id;
    END IF;

    INSERT INTO flight_turnaround (
        aircraft_id,
        stand_id,
        arrival_flight_number,
        departure_flight_number,
        scheduled_arrival,
        scheduled_departure,
        flight_category,
        status
    )
    VALUES (
        p_aircraft_id,
        v_stand_id,
        p_arrival_flight,
        p_departure_flight,
        p_scheduled_arrival,
        p_scheduled_departure,
        p_flight_category,
        'Planned'
    )
    RETURNING id INTO p_turnaround_id;
END;
$$;

COMMENT ON PROCEDURE sp_schedule_turnaround(BIGINT, BIGINT, VARCHAR, VARCHAR, TIMESTAMPTZ, TIMESTAMPTZ, VARCHAR, BIGINT) IS
    'Транзакційна реєстрація планового візиту ПС із перевіркою чи автопідбором вільної сумісної стоянки (БП-3, БП-4, БП-5)';

-- 8. Комплексне створення наряду з атомарним призначенням спецтехніки та бригади (БП-6..БП-11)
--    Примітка: INOUT ... DEFAULT NULL зберігає порядок параметрів за SPEC (PostgreSQL забороняє OUT після DEFAULT)
CREATE OR REPLACE PROCEDURE sp_create_service_order_with_resources(
    IN    p_turnaround_id    BIGINT,
    IN    p_service_type_id  BIGINT,
    IN    p_dispatcher_id    BIGINT,
    IN    p_planned_start    TIMESTAMPTZ,
    IN    p_planned_end      TIMESTAMPTZ,
    IN    p_quantity         NUMERIC,
    IN    p_employee_ids     BIGINT[],
    IN    p_equipment_ids    BIGINT[],
    IN    p_notes            TEXT DEFAULT NULL,
    INOUT p_service_order_id BIGINT DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_order_status  VARCHAR(20);
    v_equipment_id  BIGINT;
    v_employee_id   BIGINT;
    v_emp_idx       INTEGER := 0;
BEGIN
    IF p_planned_end <= p_planned_start THEN
        RAISE EXCEPTION
            '[БП-6] Плановий час завершення наряду (%) має бути пізніше планового початку (%).',
            p_planned_end, p_planned_start;
    END IF;

    v_order_status := CASE
        WHEN COALESCE(array_length(p_employee_ids, 1), 0) > 0
          OR COALESCE(array_length(p_equipment_ids, 1), 0) > 0
        THEN 'Assigned'
        ELSE 'Planned'
    END;

    -- 1. Створення основного наряду
    INSERT INTO service_order (
        turnaround_id,
        service_type_id,
        dispatcher_id,
        planned_start,
        planned_end,
        quantity,
        status,
        notes
    )
    VALUES (
        p_turnaround_id,
        p_service_type_id,
        p_dispatcher_id,
        p_planned_start,
        p_planned_end,
        p_quantity,
        v_order_status,
        p_notes
    )
    RETURNING id INTO p_service_order_id;

    -- 2. Резервування спецтехніки GSE (тригер перевіряє БП-10, EXCLUDE перевіряє БП-11)
    IF p_equipment_ids IS NOT NULL THEN
        FOREACH v_equipment_id IN ARRAY p_equipment_ids LOOP
            INSERT INTO equipment_assignment (
                service_order_id,
                equipment_id,
                assigned_from,
                assigned_to,
                engine_hours_used
            )
            VALUES (
                p_service_order_id,
                v_equipment_id,
                p_planned_start,
                p_planned_end,
                0
            );
        END LOOP;
    END IF;

    -- 3. Призначення бригади (тригер перевіряє БП-8 із урахуванням спецтехніки, EXCLUDE перевіряє БП-9)
    IF p_employee_ids IS NOT NULL THEN
        FOREACH v_employee_id IN ARRAY p_employee_ids LOOP
            v_emp_idx := v_emp_idx + 1;
            INSERT INTO crew_assignment (
                service_order_id,
                employee_id,
                assignment_role,
                started_at,
                finished_at
            )
            VALUES (
                p_service_order_id,
                v_employee_id,
                CASE WHEN v_emp_idx = 1 THEN 'Lead' ELSE 'Operator' END,
                p_planned_start,
                p_planned_end
            );
        END LOOP;
    END IF;
END;
$$;

COMMENT ON PROCEDURE sp_create_service_order_with_resources(BIGINT, BIGINT, BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, BIGINT[], BIGINT[], TEXT, BIGINT) IS
    'Атомарне створення наряду на обслуговування з призначенням спецтехніки та бригади в одній транзакції (БП-6–БП-11)';

-- 9. Завершення виконання наряду з фіксацією фактичного часу, обсягу та мотогодин (БП-6)
CREATE OR REPLACE PROCEDURE sp_complete_service_order(
    IN p_service_order_id BIGINT,
    IN p_actual_start     TIMESTAMPTZ,
    IN p_actual_end       TIMESTAMPTZ,
    IN p_actual_quantity  NUMERIC,
    IN p_engine_hours     NUMERIC DEFAULT NULL,
    IN p_notes            TEXT DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_current_status VARCHAR(20);
BEGIN
    SELECT so.status
      INTO v_current_status
      FROM service_order so
     WHERE so.id = p_service_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-6] Наряд id=% не знайдено.', p_service_order_id;
    END IF;

    IF v_current_status = 'Cancelled' THEN
        RAISE EXCEPTION '[БП-6] Неможливо завершити скасований наряд id=%.', p_service_order_id;
    END IF;

    IF p_actual_start IS NULL OR p_actual_end IS NULL OR p_actual_end < p_actual_start THEN
        RAISE EXCEPTION
            '[БП-6] Некоректний фактичний інтервал виконання наряду id=% (%..%).',
            p_service_order_id, p_actual_start, p_actual_end;
    END IF;

    UPDATE service_order
       SET actual_start = p_actual_start,
           actual_end   = p_actual_end,
           quantity     = COALESCE(p_actual_quantity, quantity),
           status       = 'Completed',
           notes        = COALESCE(p_notes, notes)
     WHERE id = p_service_order_id;

    -- Синхронізація інтервалів у призначеннях виконується лише за додатної тривалості (>),
    -- щоб не порушити CHECK (finished_at > started_at) та EXCLUDE tstzrange
    IF p_actual_end > p_actual_start THEN
        UPDATE crew_assignment
           SET started_at  = p_actual_start,
               finished_at = p_actual_end
         WHERE service_order_id = p_service_order_id;

        UPDATE equipment_assignment
           SET assigned_from     = p_actual_start,
               assigned_to       = p_actual_end,
               engine_hours_used = COALESCE(p_engine_hours, engine_hours_used)
         WHERE service_order_id = p_service_order_id;
    ELSIF p_engine_hours IS NOT NULL THEN
        UPDATE equipment_assignment
           SET engine_hours_used = p_engine_hours
         WHERE service_order_id = p_service_order_id;
    END IF;
END;
$$;

COMMENT ON PROCEDURE sp_complete_service_order(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, NUMERIC, TEXT) IS
    'Фіксація виконання наряду, фактичних часових меж, обсягу послуги та напрацьованих мотогодин (БП-6)';

-- 10. Автоматичне формування рахунку-фактури та його позицій за договором за період (БП-16, БП-17, БП-18, БП-19)
CREATE OR REPLACE PROCEDURE sp_generate_invoice_for_contract(
    IN  p_contract_id  BIGINT,
    IN  p_period_from  DATE,
    IN  p_period_to    DATE,
    IN  p_issued_by_id BIGINT,
    OUT p_invoice_id   BIGINT
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_airline_id         BIGINT;
    v_payment_terms_days SMALLINT;
    v_orders_count       INTEGER;
    v_tariff             RECORD;
    v_rec                RECORD;
    v_currency           VARCHAR(3) := 'USD';
BEGIN
    IF p_period_to < p_period_from THEN
        RAISE EXCEPTION
            '[БП-16] Кінцева дата періоду білінгу (%) менша за початкову (%).',
            p_period_to, p_period_from;
    END IF;

    SELECT hc.airline_id, hc.payment_terms_days
      INTO v_airline_id, v_payment_terms_days
      FROM handling_contract hc
     WHERE hc.id = p_contract_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-16] Договір id=% не знайдено.', p_contract_id;
    END IF;

    -- Перевіряємо наявність невиставлених виконаних нарядів до створення заголовка рахунку
    SELECT COUNT(*)
      INTO v_orders_count
      FROM service_order so
      JOIN flight_turnaround ft ON ft.id = so.turnaround_id
      JOIN aircraft a ON a.id = ft.aircraft_id
     WHERE a.airline_id = v_airline_id
       AND so.status = 'Completed'
       AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)
           BETWEEN p_period_from AND p_period_to
       AND NOT EXISTS (
           SELECT 1
             FROM invoice_line il
            WHERE il.service_order_id = so.id
       );

    IF v_orders_count = 0 THEN
        RAISE EXCEPTION
            '[БП-16, БП-17] За договором id=% у періоді %..% відсутні невиставлені наряди у статусі Completed.',
            p_contract_id, p_period_from, p_period_to;
    END IF;

    -- Створення заголовка рахунку (номер генерується автоматично через seq_invoice_number)
    INSERT INTO invoice (
        contract_id,
        issued_by_id,
        issue_date,
        due_date,
        total_amount,
        currency,
        status
    )
    VALUES (
        p_contract_id,
        p_issued_by_id,
        CURRENT_DATE,
        CURRENT_DATE + v_payment_terms_days,
        0.00,
        v_currency,
        'Issued'
    )
    RETURNING id INTO p_invoice_id;

    -- Формування позицій рахунку з фіксацією чинного тарифу на дату виконання наряду
    FOR v_rec IN
        SELECT
            so.id AS service_order_id,
            so.service_type_id,
            so.quantity,
            at.wingspan_category,
            COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE) AS service_date
          FROM service_order so
          JOIN flight_turnaround ft ON ft.id = so.turnaround_id
          JOIN aircraft a ON a.id = ft.aircraft_id
          JOIN aircraft_type at ON at.id = a.aircraft_type_id
         WHERE a.airline_id = v_airline_id
           AND so.status = 'Completed'
           AND COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE)
               BETWEEN p_period_from AND p_period_to
           AND NOT EXISTS (
               SELECT 1
                 FROM invoice_line il
                WHERE il.service_order_id = so.id
           )
         ORDER BY so.id
    LOOP
        SELECT t.tariff_id, t.unit_price, t.currency
          INTO v_tariff
          FROM fn_get_active_tariff(v_rec.service_type_id, v_rec.wingspan_category, v_rec.service_date) t;

        IF v_tariff.tariff_id IS NULL THEN
            RAISE EXCEPTION
                '[БП-13] Не знайдено чинного тарифу для service_type_id=%, категорії % на дату %.',
                v_rec.service_type_id, v_rec.wingspan_category, v_rec.service_date;
        END IF;

        IF v_tariff.currency <> v_currency THEN
            RAISE EXCEPTION
                '[БП-16, БП-17] Валюта тарифу (%) для service_type_id=% не збігається з валютою рахунку (%).',
                v_tariff.currency, v_rec.service_type_id, v_currency;
        END IF;

        INSERT INTO invoice_line (
            invoice_id,
            service_order_id,
            tariff_id,
            quantity,
            applied_unit_price
        )
        VALUES (
            p_invoice_id,
            v_rec.service_order_id,
            v_tariff.tariff_id,
            v_rec.quantity,
            v_tariff.unit_price
        );
    END LOOP;
END;
$$;

COMMENT ON PROCEDURE sp_generate_invoice_for_contract(BIGINT, DATE, DATE, BIGINT, BIGINT) IS
    'Пакетне формування рахунку-фактури та його позицій за всі невиставлені Completed-наряди договору за період (БП-16, БП-17, БП-18, БП-19)';

-- 11. Реєстрація інциденту затримки рейсу з автопідстановкою відповідальної сторони з DelayCode (БП-14, БП-15)
--     Примітка: INOUT ... DEFAULT NULL зберігає порядок параметрів за SPEC (PostgreSQL забороняє OUT після DEFAULT)
CREATE OR REPLACE PROCEDURE sp_register_delay_incident(
    IN    p_turnaround_id     BIGINT,
    IN    p_delay_code_id     BIGINT,
    IN    p_reported_by_id    BIGINT,
    IN    p_delay_minutes     SMALLINT,
    IN    p_service_order_id  BIGINT DEFAULT NULL,
    IN    p_responsible_party VARCHAR DEFAULT NULL,
    IN    p_description       TEXT DEFAULT NULL,
    INOUT p_incident_id       BIGINT DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_responsible_party VARCHAR(30);
BEGIN
    IF p_responsible_party IS NULL THEN
        SELECT dc.default_responsible_party
          INTO v_responsible_party
          FROM delay_code dc
         WHERE dc.id = p_delay_code_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION '[БП-14] Код затримки IATA з id=% не знайдено.', p_delay_code_id;
        END IF;
    ELSE
        v_responsible_party := p_responsible_party;
    END IF;

    INSERT INTO delay_incident (
        turnaround_id,
        service_order_id,
        delay_code_id,
        reported_by_id,
        delay_minutes,
        responsible_party,
        description
    )
    VALUES (
        p_turnaround_id,
        p_service_order_id,
        p_delay_code_id,
        p_reported_by_id,
        p_delay_minutes,
        v_responsible_party,
        p_description
    )
    RETURNING id INTO p_incident_id;
END;
$$;

COMMENT ON PROCEDURE sp_register_delay_incident(BIGINT, BIGINT, BIGINT, SMALLINT, BIGINT, VARCHAR, TEXT, BIGINT) IS
    'Реєстрація затримки рейсу з автоматичною підстановкою відповідальної сторони за кодом IATA (БП-14, БП-15)';

-- =============================================================================
-- ЧАСТИНА 3. ПРИНЦИП НАЙМЕНШИХ ПРИВІЛЕЇВ: REVOKE PUBLIC ТА МАТРИЦЯ GRANT EXECUTE
-- =============================================================================

-- Скидання права EXECUTE за замовчуванням для PUBLIC на всі 11 програмних об'єктів
REVOKE ALL ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_calculate_turnaround_cost(BIGINT) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_get_expiring_permits_and_inspections(INTEGER) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) FROM PUBLIC;

REVOKE ALL ON PROCEDURE sp_schedule_turnaround(BIGINT, BIGINT, VARCHAR, VARCHAR, TIMESTAMPTZ, TIMESTAMPTZ, VARCHAR, BIGINT) FROM PUBLIC;
REVOKE ALL ON PROCEDURE sp_create_service_order_with_resources(BIGINT, BIGINT, BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, BIGINT[], BIGINT[], TEXT, BIGINT) FROM PUBLIC;
REVOKE ALL ON PROCEDURE sp_complete_service_order(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, NUMERIC, TEXT) FROM PUBLIC;
REVOKE ALL ON PROCEDURE sp_generate_invoice_for_contract(BIGINT, DATE, DATE, BIGINT, BIGINT) FROM PUBLIC;
REVOKE ALL ON PROCEDURE sp_register_delay_incident(BIGINT, BIGINT, BIGINT, SMALLINT, BIGINT, VARCHAR, TEXT, BIGINT) FROM PUBLIC;

-- Скидання попередніх прав ролей для 100% ідемпотентності
REVOKE ALL ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON FUNCTION fn_calculate_turnaround_cost(BIGINT) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON FUNCTION fn_get_expiring_permits_and_inspections(INTEGER) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;

REVOKE ALL ON PROCEDURE sp_schedule_turnaround(BIGINT, BIGINT, VARCHAR, VARCHAR, TIMESTAMPTZ, TIMESTAMPTZ, VARCHAR, BIGINT) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON PROCEDURE sp_create_service_order_with_resources(BIGINT, BIGINT, BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, BIGINT[], BIGINT[], TEXT, BIGINT) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON PROCEDURE sp_complete_service_order(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, NUMERIC, TEXT) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON PROCEDURE sp_generate_invoice_for_contract(BIGINT, DATE, DATE, BIGINT, BIGINT) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON PROCEDURE sp_register_delay_incident(BIGINT, BIGINT, BIGINT, SMALLINT, BIGINT, VARCHAR, TEXT, BIGINT) FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;

-- 1) db_admin: усі 11 об'єктів
GRANT EXECUTE ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) TO db_admin;
GRANT EXECUTE ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) TO db_admin;
GRANT EXECUTE ON FUNCTION fn_calculate_turnaround_cost(BIGINT) TO db_admin;
GRANT EXECUTE ON FUNCTION fn_get_expiring_permits_and_inspections(INTEGER) TO db_admin;
GRANT EXECUTE ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) TO db_admin;
GRANT EXECUTE ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) TO db_admin;
GRANT EXECUTE ON PROCEDURE sp_schedule_turnaround(BIGINT, BIGINT, VARCHAR, VARCHAR, TIMESTAMPTZ, TIMESTAMPTZ, VARCHAR, BIGINT) TO db_admin;
GRANT EXECUTE ON PROCEDURE sp_create_service_order_with_resources(BIGINT, BIGINT, BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, BIGINT[], BIGINT[], TEXT, BIGINT) TO db_admin;
GRANT EXECUTE ON PROCEDURE sp_complete_service_order(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, NUMERIC, TEXT) TO db_admin;
GRANT EXECUTE ON PROCEDURE sp_generate_invoice_for_contract(BIGINT, DATE, DATE, BIGINT, BIGINT) TO db_admin;
GRANT EXECUTE ON PROCEDURE sp_register_delay_incident(BIGINT, BIGINT, BIGINT, SMALLINT, BIGINT, VARCHAR, TEXT, BIGINT) TO db_admin;

-- 2) handling_dispatcher: усі 6 функцій + 4 операційні процедури (БЕЗ sp_generate_invoice_for_contract)
GRANT EXECUTE ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) TO handling_dispatcher;
GRANT EXECUTE ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) TO handling_dispatcher;
GRANT EXECUTE ON FUNCTION fn_calculate_turnaround_cost(BIGINT) TO handling_dispatcher;
GRANT EXECUTE ON FUNCTION fn_get_expiring_permits_and_inspections(INTEGER) TO handling_dispatcher;
GRANT EXECUTE ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) TO handling_dispatcher;
GRANT EXECUTE ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) TO handling_dispatcher;
GRANT EXECUTE ON PROCEDURE sp_schedule_turnaround(BIGINT, BIGINT, VARCHAR, VARCHAR, TIMESTAMPTZ, TIMESTAMPTZ, VARCHAR, BIGINT) TO handling_dispatcher;
GRANT EXECUTE ON PROCEDURE sp_create_service_order_with_resources(BIGINT, BIGINT, BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, BIGINT[], BIGINT[], TEXT, BIGINT) TO handling_dispatcher;
GRANT EXECUTE ON PROCEDURE sp_complete_service_order(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, NUMERIC, TEXT) TO handling_dispatcher;
GRANT EXECUTE ON PROCEDURE sp_register_delay_incident(BIGINT, BIGINT, BIGINT, SMALLINT, BIGINT, VARCHAR, TEXT, BIGINT) TO handling_dispatcher;

-- 3) ramp_supervisor: 4 функції та 2 процедури (завершення наряду та реєстрація затримки)
GRANT EXECUTE ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) TO ramp_supervisor;
GRANT EXECUTE ON FUNCTION fn_get_expiring_permits_and_inspections(INTEGER) TO ramp_supervisor;
GRANT EXECUTE ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) TO ramp_supervisor;
GRANT EXECUTE ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) TO ramp_supervisor;
GRANT EXECUTE ON PROCEDURE sp_complete_service_order(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ, NUMERIC, NUMERIC, TEXT) TO ramp_supervisor;
GRANT EXECUTE ON PROCEDURE sp_register_delay_incident(BIGINT, BIGINT, BIGINT, SMALLINT, BIGINT, VARCHAR, TEXT, BIGINT) TO ramp_supervisor;

-- 4) billing_manager: 3 функції та процедура генерації рахунку
GRANT EXECUTE ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) TO billing_manager;
GRANT EXECUTE ON FUNCTION fn_calculate_turnaround_cost(BIGINT) TO billing_manager;
GRANT EXECUTE ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) TO billing_manager;
GRANT EXECUTE ON PROCEDURE sp_generate_invoice_for_contract(BIGINT, DATE, DATE, BIGINT, BIGINT) TO billing_manager;

-- 5) analytics_viewer: 5 аналітичних функцій (БЕЗ fn_get_expiring_permits_and_inspections і БЕЗ жодної sp_*)
GRANT EXECUTE ON FUNCTION fn_get_active_tariff(BIGINT, VARCHAR, DATE) TO analytics_viewer;
GRANT EXECUTE ON FUNCTION fn_find_available_stands(BIGINT, TIMESTAMPTZ, TIMESTAMPTZ) TO analytics_viewer;
GRANT EXECUTE ON FUNCTION fn_calculate_turnaround_cost(BIGINT) TO analytics_viewer;
GRANT EXECUTE ON FUNCTION fn_airline_delay_stats(BIGINT, DATE, DATE) TO analytics_viewer;
GRANT EXECUTE ON FUNCTION fn_equipment_utilization_rate(TIMESTAMPTZ, TIMESTAMPTZ) TO analytics_viewer;
