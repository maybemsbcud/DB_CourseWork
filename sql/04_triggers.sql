-- =============================================================================
-- Файл: sql/04_triggers.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: Ідемпотентне створення 10 тригерів на основі 9 тригерних функцій
--              (9 row-level + 1 statement-level, SECURITY DEFINER SET search_path = public, pg_temp)
--              для забезпечення бізнес-правил БП-3, БП-5, БП-6, БП-7, БП-8, БП-10,
--              БП-12, БП-14, БП-15, БП-16, БП-17, БП-18, БП-19.
-- Сумісність: Підтримує обидва порядки накатування (03 -> 04 та 04 -> 03).
-- =============================================================================

-- =============================================================================
-- 1. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: flight_turnaround (БП-3, БП-5)
-- =============================================================================

-- Перевірка габаритної сумісності стоянки, її експлуатаційного статусу та мінімального часу розвороту ПС
CREATE OR REPLACE FUNCTION fn_trg_check_stand_compatibility()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_aircraft_wingspan  VARCHAR(1);
    v_min_turnaround_min SMALLINT;
    v_stand_wingspan     VARCHAR(1);
    v_stand_status       VARCHAR(20);
    v_stand_number       VARCHAR(15);
    v_wingspan_order     CONSTANT TEXT[] := ARRAY['A', 'B', 'C', 'D', 'E', 'F'];
BEGIN
    -- Отримання технічних характеристик типу ПС для конкретного борту
    SELECT at.wingspan_category, at.min_turnaround_min
      INTO v_aircraft_wingspan, v_min_turnaround_min
      FROM aircraft a
      JOIN aircraft_type at ON at.id = a.aircraft_type_id
     WHERE a.id = NEW.aircraft_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-3] Борт ПС з id=% не знайдено у довіднику aircraft.', NEW.aircraft_id;
    END IF;

    -- БП-5: Плановий час розвороту має бути не меншим за норматив для типу ПС
    IF (NEW.scheduled_departure - NEW.scheduled_arrival) < make_interval(mins => v_min_turnaround_min) THEN
        RAISE EXCEPTION
            '[БП-5] Плановий час розвороту (% -> %) менший за нормативний мінімум % хв для категорії ПС %.',
            NEW.scheduled_arrival, NEW.scheduled_departure, v_min_turnaround_min, v_aircraft_wingspan;
    END IF;

    -- БП-3: Перевірка стоянки, якщо вона призначена нескасованому візиту
    IF NEW.stand_id IS NOT NULL AND NEW.status <> 'Cancelled' THEN
        SELECT s.max_wingspan_category, s.status, s.stand_number
          INTO v_stand_wingspan, v_stand_status, v_stand_number
          FROM stand s
         WHERE s.id = NEW.stand_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION '[БП-3] Стоянку з id=% не знайдено.', NEW.stand_id;
        END IF;

        IF v_stand_status IN ('Maintenance', 'Closed') THEN
            RAISE EXCEPTION
                '[БП-3] Стоянка % (id=%) недоступна для обслуговування, поточний статус: %.',
                v_stand_number, NEW.stand_id, v_stand_status;
        END IF;

        IF array_position(v_wingspan_order, v_aircraft_wingspan)
           > array_position(v_wingspan_order, v_stand_wingspan) THEN
            RAISE EXCEPTION
                '[БП-3] Категорія розмаху крила ПС (%) перевищує допустиму категорію стоянки % (%).',
                v_aircraft_wingspan, v_stand_number, v_stand_wingspan;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_check_stand_compatibility() IS
    'Тригерна функція перевірки сумісності стоянки та мінімального часу розвороту ПС (БП-3, БП-5)';

DROP TRIGGER IF EXISTS trg_check_stand_compatibility ON flight_turnaround;
CREATE TRIGGER trg_check_stand_compatibility
    BEFORE INSERT OR UPDATE ON flight_turnaround
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_check_stand_compatibility();

-- =============================================================================
-- 2–3. ПАРАМЕТРИЗОВАНА ТРИГЕРНА ФУНКЦІЯ АВТОРА ДОКУМЕНТА (БП-6, БП-7, БП-12, БП-17)
--      Використовується тригерами на service_order та equipment_inspection
-- =============================================================================

-- Перевірка штатної ролі автора документа через TG_ARGV[0], стану візиту та блокування включеного до рахунку наряду
CREATE OR REPLACE FUNCTION fn_trg_check_document_author_role()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_required_role  TEXT := TG_ARGV[0];
    v_author_id      BIGINT;
    v_author_status  VARCHAR(20);
    v_has_role       BOOLEAN;
    v_turn_status    VARCHAR(20);
BEGIN
    IF TG_TABLE_NAME = 'service_order' THEN
        -- БП-17: Захист наряду, що вже включений до рахунку-фактури, від зміни ключових білінгових атрибутів
        IF TG_OP = 'UPDATE' AND (
            NEW.status IS DISTINCT FROM OLD.status
            OR NEW.quantity IS DISTINCT FROM OLD.quantity
            OR NEW.service_type_id IS DISTINCT FROM OLD.service_type_id
        ) THEN
            IF EXISTS (SELECT 1 FROM invoice_line il WHERE il.service_order_id = OLD.id) THEN
                RAISE EXCEPTION
                    '[БП-17] Заборонено змінювати статус, вид послуги або обсяг вже включеного до рахунку наряду id=%.',
                    OLD.id;
            END IF;
        END IF;

        -- БП-7: Роль диспетчера перевіряється при INSERT або зміні dispatcher_id
        IF TG_OP = 'INSERT' OR NEW.dispatcher_id IS DISTINCT FROM OLD.dispatcher_id THEN
            v_author_id := NEW.dispatcher_id;

            SELECT e.status
              INTO v_author_status
              FROM employee e
             WHERE e.id = v_author_id;

            IF NOT FOUND OR v_author_status <> 'Active' THEN
                RAISE EXCEPTION
                    '[БП-7] Працівник id=% не існує або не має статусу Active для створення наряду.',
                    v_author_id;
            END IF;

            SELECT EXISTS (
                SELECT 1
                  FROM employee_role er
                  JOIN role r ON r.id = er.role_id
                 WHERE er.employee_id = v_author_id
                   AND r.name = v_required_role
            ) INTO v_has_role;

            IF NOT v_has_role THEN
                RAISE EXCEPTION
                    '[БП-7] Працівник id=% не має обов''язкової штатної ролі "%".',
                    v_author_id, v_required_role;
            END IF;
        END IF;

        -- БП-6: Нескасований наряд не можна прив''язувати до скасованого візиту ПС
        IF NEW.status <> 'Cancelled' THEN
            SELECT ft.status
              INTO v_turn_status
              FROM flight_turnaround ft
             WHERE ft.id = NEW.turnaround_id;

            IF NOT FOUND THEN
                RAISE EXCEPTION '[БП-6] Візит ПС з id=% не знайдено.', NEW.turnaround_id;
            END IF;

            IF v_turn_status = 'Cancelled' THEN
                RAISE EXCEPTION
                    '[БП-6] Неможливо створити або активувати наряд для скасованого візиту ПС (turnaround_id=%).',
                    NEW.turnaround_id;
            END IF;
        END IF;

    ELSIF TG_TABLE_NAME = 'equipment_inspection' THEN
        -- БП-7, БП-12: Інспектор технічного огляду перевіряється при INSERT або зміні inspector_id
        IF TG_OP = 'INSERT' OR NEW.inspector_id IS DISTINCT FROM OLD.inspector_id THEN
            v_author_id := NEW.inspector_id;

            SELECT e.status
              INTO v_author_status
              FROM employee e
             WHERE e.id = v_author_id;

            IF NOT FOUND OR v_author_status <> 'Active' THEN
                RAISE EXCEPTION
                    '[БП-7] Працівник id=% не існує або не має статусу Active для підписання акта огляду.',
                    v_author_id;
            END IF;

            SELECT EXISTS (
                SELECT 1
                  FROM employee_role er
                  JOIN role r ON r.id = er.role_id
                 WHERE er.employee_id = v_author_id
                   AND r.name = v_required_role
            ) INTO v_has_role;

            IF NOT v_has_role THEN
                RAISE EXCEPTION
                    '[БП-7] Працівник id=% не має обов''язкової штатної ролі "%".',
                    v_author_id, v_required_role;
            END IF;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_check_document_author_role() IS
    'Параметризована тригерна функція перевірки штатної ролі автора документа через TG_ARGV[0] та блокування змін у виставленому наряді (БП-6, БП-7, БП-12, БП-17)';

DROP TRIGGER IF EXISTS trg_check_service_order_dispatcher ON service_order;
CREATE TRIGGER trg_check_service_order_dispatcher
    BEFORE INSERT OR UPDATE ON service_order
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_check_document_author_role('Dispatcher');

DROP TRIGGER IF EXISTS trg_check_inspection_author ON equipment_inspection;
CREATE TRIGGER trg_check_inspection_author
    BEFORE INSERT OR UPDATE ON equipment_inspection
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_check_document_author_role('GSEInspector');

-- =============================================================================
-- 4. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: invoice (БП-7, БП-16)
-- =============================================================================

-- Валідація ролі автора рахунку-фактури та чинності договору на дату виставлення
CREATE OR REPLACE FUNCTION fn_trg_validate_invoice_contract()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_issuer_status   VARCHAR(20);
    v_has_role        BOOLEAN;
    v_valid_from      DATE;
    v_valid_to        DATE;
    v_contract_status VARCHAR(20);
BEGIN
    -- БП-16: Захист денормалізованої підсумкової суми рахунку total_amount
    IF TG_OP = 'UPDATE' AND NEW.total_amount IS DISTINCT FROM OLD.total_amount AND pg_trigger_depth() <= 1 THEN
        RAISE EXCEPTION
            '[БП-16] Поле invoice.total_amount підтримується автоматично тригером trg_recalc_invoice_total і не може змінюватися вручну.';
    END IF;

    IF TG_OP = 'INSERT'
       AND NEW.total_amount <> 0
       AND COALESCE(NULLIF(current_setting('role', true), 'none'), session_user) <> 'postgres' THEN
        RAISE EXCEPTION
            '[БП-16] Початкова сума нового рахунку total_amount повинна дорівнювати 0.00 (перераховується автоматично за позиціями invoice_line).';
    END IF;

    -- БП-7: Перевірка автора рахунку при INSERT або зміні issued_by_id
    IF TG_OP = 'INSERT' OR NEW.issued_by_id IS DISTINCT FROM OLD.issued_by_id THEN
        SELECT e.status
          INTO v_issuer_status
          FROM employee e
         WHERE e.id = NEW.issued_by_id;

        IF NOT FOUND OR v_issuer_status <> 'Active' THEN
            RAISE EXCEPTION
                '[БП-7] Працівник id=% не існує або не має статусу Active для виставлення рахунку.',
                NEW.issued_by_id;
        END IF;

        SELECT EXISTS (
            SELECT 1
              FROM employee_role er
              JOIN role r ON r.id = er.role_id
             WHERE er.employee_id = NEW.issued_by_id
               AND r.name = 'BillingManager'
        ) INTO v_has_role;

        IF NOT v_has_role THEN
            RAISE EXCEPTION
                '[БП-7] Працівник id=% не має штатної ролі "BillingManager" для виставлення рахунку.',
                NEW.issued_by_id;
        END IF;
    END IF;

    -- БП-16: Перевірка меж дії договору та його статусу відносно статусу рахунку
    SELECT hc.valid_from, hc.valid_to, hc.status
      INTO v_valid_from, v_valid_to, v_contract_status
      FROM handling_contract hc
     WHERE hc.id = NEW.contract_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-16] Договір наземного обслуговування id=% не знайдено.', NEW.contract_id;
    END IF;

    IF NEW.issue_date < v_valid_from OR NEW.issue_date > v_valid_to THEN
        RAISE EXCEPTION
            '[БП-16] Дата виставлення рахунку (%) виходить за межі дії договору id=% (%..%).',
            NEW.issue_date, NEW.contract_id, v_valid_from, v_valid_to;
    END IF;

    IF NEW.status IN ('Draft', 'Issued') THEN
        IF v_contract_status <> 'Active' THEN
            RAISE EXCEPTION
                '[БП-16] Рахунок у статусі "%" може бути виставлений лише за Active договором (поточний статус договору id=%: "%").',
                NEW.status, NEW.contract_id, v_contract_status;
        END IF;
    ELSE
        IF v_contract_status NOT IN ('Active', 'Expired', 'Terminated') THEN
            RAISE EXCEPTION
                '[БП-16] Неприпустимий статус договору "%" для історичного рахунку (contract_id=%).',
                v_contract_status, NEW.contract_id;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_validate_invoice_contract() IS
    'Тригерна функція перевірки повноважень BillingManager та чинності договору при створенні/оновленні рахунку (БП-7, БП-16)';

DROP TRIGGER IF EXISTS trg_validate_invoice_contract ON invoice;
CREATE TRIGGER trg_validate_invoice_contract
    BEFORE INSERT OR UPDATE ON invoice
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_validate_invoice_contract();

-- =============================================================================
-- 5. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: crew_assignment (БП-8)
-- =============================================================================

-- Контроль кадрового статусу, операційної ролі, строку дії та категорії перонного допуску працівника
CREATE OR REPLACE FUNCTION fn_trg_check_employee_role_and_permit()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_order_status       VARCHAR(20);
    v_emp_status         VARCHAR(20);
    v_permit_category    VARCHAR(20);
    v_permit_valid_until DATE;
    v_has_ops_role       BOOLEAN;
    v_work_date          DATE;
    v_emp_rank           INTEGER;
    v_max_eq_rank        INTEGER;
BEGIN
    -- Заборона призначень на скасований наряд
    SELECT so.status
      INTO v_order_status
      FROM service_order so
     WHERE so.id = NEW.service_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-8] Наряд id=% не знайдено.', NEW.service_order_id;
    END IF;

    IF v_order_status = 'Cancelled' THEN
        RAISE EXCEPTION
            '[БП-8] Неможливо призначити персонал на скасований наряд (service_order_id=%).',
            NEW.service_order_id;
    END IF;

    -- Отримання кадрових даних та перонного допуску працівника
    SELECT e.status, e.permit_category, e.permit_valid_until
      INTO v_emp_status, v_permit_category, v_permit_valid_until
      FROM employee e
     WHERE e.id = NEW.employee_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-8] Працівника з id=% не знайдено.', NEW.employee_id;
    END IF;

    IF v_emp_status <> 'Active' THEN
        RAISE EXCEPTION
            '[БП-8] Працівник id=% не може бути призначений на наряд, оскільки його статус "%".',
            NEW.employee_id, v_emp_status;
    END IF;

    -- Перевірка наявності хоча б однієї операційної ролі на пероні
    SELECT EXISTS (
        SELECT 1
          FROM employee_role er
          JOIN role r ON r.id = er.role_id
         WHERE er.employee_id = NEW.employee_id
           AND r.name IN ('RampAgent', 'EquipmentOperator', 'RampSupervisor')
    ) INTO v_has_ops_role;

    IF NOT v_has_ops_role THEN
        RAISE EXCEPTION
            '[БП-8] Працівник id=% не має операційної ролі перону (RampAgent/EquipmentOperator/RampSupervisor).',
            NEW.employee_id;
    END IF;

    -- Перевірка наявності та чинності перонного допуску на дату завершення робіт (UTC)
    v_work_date := (NEW.finished_at AT TIME ZONE 'UTC')::DATE;

    IF v_permit_category IS NULL OR v_permit_valid_until IS NULL THEN
        RAISE EXCEPTION
            '[БП-8] Працівник id=% не має оформленого перонного допуску.',
            NEW.employee_id;
    END IF;

    IF v_permit_valid_until < v_work_date THEN
        RAISE EXCEPTION
            '[БП-8] Перонний допуск працівника id=% (дійсний до %) прострочений на дату робіт (%).',
            NEW.employee_id, v_permit_valid_until, v_work_date;
    END IF;

    -- Перевірка ієрархії категорій допуску відносно вже призначеної на цей наряд спецтехніки
    v_emp_rank := CASE v_permit_category
        WHEN 'L1_RAMP'       THEN 1
        WHEN 'L2_GSE'        THEN 2
        WHEN 'L3_TOW'        THEN 3
        WHEN 'L4_FUEL_DEICE' THEN 4
        ELSE 0
    END;

    SELECT MAX(
        CASE et.required_permit_category
            WHEN 'L1_RAMP'       THEN 1
            WHEN 'L2_GSE'        THEN 2
            WHEN 'L3_TOW'        THEN 3
            WHEN 'L4_FUEL_DEICE' THEN 4
            ELSE 0
        END
    )
      INTO v_max_eq_rank
      FROM equipment_assignment ea
      JOIN equipment e ON e.id = ea.equipment_id
      JOIN equipment_type et ON et.id = e.equipment_type_id
     WHERE ea.service_order_id = NEW.service_order_id;

    IF v_max_eq_rank IS NOT NULL AND v_emp_rank < v_max_eq_rank THEN
        RAISE EXCEPTION
            '[БП-8] Категорія допуску працівника id=% (%) недостатня для спецтехніки наряду id=% (потрібен рівень >= %).',
            NEW.employee_id, v_permit_category, NEW.service_order_id, v_max_eq_rank;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_check_employee_role_and_permit() IS
    'Тригерна функція контролю кадрового статусу, операційної ролі та ієрархії перонного допуску працівника (БП-8)';

DROP TRIGGER IF EXISTS trg_check_employee_role_and_permit ON crew_assignment;
CREATE TRIGGER trg_check_employee_role_and_permit
    BEFORE INSERT OR UPDATE ON crew_assignment
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_check_employee_role_and_permit();

-- =============================================================================
-- 6. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: equipment_assignment (БП-10, БП-8)
-- =============================================================================

-- Контроль технічної готовності GSE, чинного позитивного акта повірки та сумісності допуску вже призначеної бригади
CREATE OR REPLACE FUNCTION fn_trg_check_equipment_readiness()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_order_status    VARCHAR(20);
    v_eq_status       VARCHAR(25);
    v_inv_number      VARCHAR(30);
    v_req_permit_cat  VARCHAR(20);
    v_req_rank        INTEGER;
    v_work_start_date DATE;
    v_work_end_date   DATE;
    v_has_valid_insp  BOOLEAN;
    v_bad_emp_id      BIGINT;
BEGIN
    -- Заборона резервування спецтехніки на скасований наряд
    SELECT so.status
      INTO v_order_status
      FROM service_order so
     WHERE so.id = NEW.service_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-10] Наряд id=% не знайдено.', NEW.service_order_id;
    END IF;

    IF v_order_status = 'Cancelled' THEN
        RAISE EXCEPTION
            '[БП-10] Неможливо призначити спецтехніку на скасований наряд (service_order_id=%).',
            NEW.service_order_id;
    END IF;

    -- Перевірка статусу справності одиниці спецтехніки
    SELECT e.status, e.inventory_number, et.required_permit_category
      INTO v_eq_status, v_inv_number, v_req_permit_cat
      FROM equipment e
      JOIN equipment_type et ON et.id = e.equipment_type_id
     WHERE e.id = NEW.equipment_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-10] Одиницю спецтехніки id=% не знайдено.', NEW.equipment_id;
    END IF;

    IF v_eq_status <> 'Serviceable' THEN
        RAISE EXCEPTION
            '[БП-10] Спецтехніка % (id=%) не готова до роботи, поточний статус: "%".',
            v_inv_number, NEW.equipment_id, v_eq_status;
    END IF;

    -- Перевірка наявності акта повірки 'Passed', що покриває весь інтервал робіт (у UTC)
    v_work_start_date := (NEW.assigned_from AT TIME ZONE 'UTC')::DATE;
    v_work_end_date   := (NEW.assigned_to AT TIME ZONE 'UTC')::DATE;

    SELECT EXISTS (
        SELECT 1
          FROM equipment_inspection ei
         WHERE ei.equipment_id = NEW.equipment_id
           AND ei.result = 'Passed'
           AND ei.inspection_date <= v_work_start_date
           AND ei.valid_until >= v_work_end_date
    ) INTO v_has_valid_insp;

    IF NOT v_has_valid_insp THEN
        RAISE EXCEPTION
            '[БП-10] Спецтехніка % (id=%) не має чинного позитивного акта повірки (Passed) на період %..%.',
            v_inv_number, NEW.equipment_id, v_work_start_date, v_work_end_date;
    END IF;

    -- БП-8 (симетрична перевірка): уже призначена на наряд бригада повинна мати достатню категорію допуску
    v_req_rank := CASE v_req_permit_cat
        WHEN 'L1_RAMP'       THEN 1
        WHEN 'L2_GSE'        THEN 2
        WHEN 'L3_TOW'        THEN 3
        WHEN 'L4_FUEL_DEICE' THEN 4
        ELSE 0
    END;

    SELECT ca.employee_id
      INTO v_bad_emp_id
      FROM crew_assignment ca
      JOIN employee emp ON emp.id = ca.employee_id
     WHERE ca.service_order_id = NEW.service_order_id
       AND (
           emp.permit_category IS NULL
           OR CASE emp.permit_category
                  WHEN 'L1_RAMP'       THEN 1
                  WHEN 'L2_GSE'        THEN 2
                  WHEN 'L3_TOW'        THEN 3
                  WHEN 'L4_FUEL_DEICE' THEN 4
                  ELSE 0
              END < v_req_rank
       )
     LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION
            '[БП-8] Призначений на наряд id=% працівник id=% не має допуску рівня "%" для спецтехніки %.',
            NEW.service_order_id, v_bad_emp_id, v_req_permit_cat, v_inv_number;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_check_equipment_readiness() IS
    'Тригерна функція контролю справності спецтехніки, чинності повірки та сумісності допуску бригади (БП-10, БП-8)';

DROP TRIGGER IF EXISTS trg_check_equipment_readiness ON equipment_assignment;
CREATE TRIGGER trg_check_equipment_readiness
    BEFORE INSERT OR UPDATE ON equipment_assignment
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_check_equipment_readiness();

-- =============================================================================
-- 7. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: delay_incident (БП-14, БП-15)
-- =============================================================================

-- Контроль узгодженості візиту ПС із нарядом при реєстрації затримки та активності автора
CREATE OR REPLACE FUNCTION fn_trg_check_delay_order_consistency()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_order_turnaround_id BIGINT;
    v_reporter_status     VARCHAR(20);
BEGIN
    -- БП-15: Якщо зазначено service_order_id, він повинен належати тому самому візиту ПС
    IF NEW.service_order_id IS NOT NULL THEN
        SELECT so.turnaround_id
          INTO v_order_turnaround_id
          FROM service_order so
         WHERE so.id = NEW.service_order_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION '[БП-15] Наряд id=% не знайдено.', NEW.service_order_id;
        END IF;

        IF v_order_turnaround_id <> NEW.turnaround_id THEN
            RAISE EXCEPTION
                '[БП-15] Наряд id=% належить візиту id=%, а не візиту id=%.',
                NEW.service_order_id, v_order_turnaround_id, NEW.turnaround_id;
        END IF;
    END IF;

    -- БП-14: Перевірка статусу працівника, що реєструє інцидент затримки
    IF TG_OP = 'INSERT' OR NEW.reported_by_id IS DISTINCT FROM OLD.reported_by_id THEN
        SELECT e.status
          INTO v_reporter_status
          FROM employee e
         WHERE e.id = NEW.reported_by_id;

        IF NOT FOUND OR v_reporter_status <> 'Active' THEN
            RAISE EXCEPTION
                '[БП-14] Працівник id=% не існує або не має статусу Active для реєстрації затримки.',
                NEW.reported_by_id;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_check_delay_order_consistency() IS
    'Тригерна функція перевірки узгодженості turnaround_id наряду та активності реєстратора затримки (БП-14, БП-15)';

DROP TRIGGER IF EXISTS trg_check_delay_order_consistency ON delay_incident;
CREATE TRIGGER trg_check_delay_order_consistency
    BEFORE INSERT OR UPDATE ON delay_incident
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_check_delay_order_consistency();

-- =============================================================================
-- 8. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: invoice_line BEFORE (БП-17, БП-18, БП-19)
-- =============================================================================

-- Валідація статусу наряду, відповідності авіакомпанії договору та борту, а також повна перевірка тарифу
CREATE OR REPLACE FUNCTION fn_trg_validate_invoice_line()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_invoice_status    VARCHAR(20);
    v_invoice_currency  VARCHAR(3);
    v_contract_airline  BIGINT;
    v_order_status      VARCHAR(20);
    v_order_stype_id    BIGINT;
    v_order_quantity    NUMERIC(10,2);
    v_service_date      DATE;
    v_aircraft_airline  BIGINT;
    v_aircraft_wingspan VARCHAR(1);
    v_tariff_stype_id   BIGINT;
    v_tariff_wingspan   VARCHAR(1);
    v_tariff_unit_price NUMERIC(12,2);
    v_tariff_currency   VARCHAR(3);
    v_tariff_valid_from DATE;
    v_tariff_valid_to   DATE;
BEGIN
    -- Перевірка статусу рахунку, його валюти та отримання авіакомпанії договору
    SELECT i.status, i.currency, hc.airline_id
      INTO v_invoice_status, v_invoice_currency, v_contract_airline
      FROM invoice i
      JOIN handling_contract hc ON hc.id = i.contract_id
     WHERE i.id = NEW.invoice_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-17] Рахунок-фактуру id=% не знайдено.', NEW.invoice_id;
    END IF;

    IF v_invoice_status = 'Cancelled' THEN
        RAISE EXCEPTION
            '[БП-17] Неможливо додавати або змінювати позиції скасованого рахунку id=%.',
            NEW.invoice_id;
    END IF;

    -- Перевірка статусу наряду, дати завершення, авіакомпанії борту та категорії розмаху крила ПС
    SELECT so.status,
           so.service_type_id,
           so.quantity,
           COALESCE((so.actual_end AT TIME ZONE 'UTC')::DATE, (so.planned_end AT TIME ZONE 'UTC')::DATE),
           a.airline_id,
           at.wingspan_category
      INTO v_order_status, v_order_stype_id, v_order_quantity, v_service_date, v_aircraft_airline, v_aircraft_wingspan
      FROM service_order so
      JOIN flight_turnaround ft ON ft.id = so.turnaround_id
      JOIN aircraft a ON a.id = ft.aircraft_id
      JOIN aircraft_type at ON at.id = a.aircraft_type_id
     WHERE so.id = NEW.service_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-17] Наряд на обслуговування id=% не знайдено.', NEW.service_order_id;
    END IF;

    -- БП-17: Білінгу підлягають лише повністю виконані наряди
    IF v_order_status <> 'Completed' THEN
        RAISE EXCEPTION
            '[БП-17] До рахунку можна включити лише наряд у статусі "Completed" (service_order_id=% має статус "%").',
            NEW.service_order_id, v_order_status;
    END IF;

    -- БП-18: Авіакомпанія договору повинна збігатися з авіакомпанією обслугованого борту
    IF v_contract_airline <> v_aircraft_airline THEN
        RAISE EXCEPTION
            '[БП-18] Невідповідність авіакомпаній: договір належить airline_id=%, а наряд id=% виконано для борту airline_id=%.',
            v_contract_airline, NEW.service_order_id, v_aircraft_airline;
    END IF;

    -- БП-19: Повна перевірка тарифу за 4 вимірами (вид послуги, категорія ПС, валюта, період чинності)
    SELECT st.service_type_id,
           st.wingspan_category,
           st.unit_price,
           st.currency,
           st.valid_from,
           COALESCE(st.valid_to, DATE '9999-12-31')
      INTO v_tariff_stype_id, v_tariff_wingspan, v_tariff_unit_price, v_tariff_currency, v_tariff_valid_from, v_tariff_valid_to
      FROM service_tariff st
     WHERE st.id = NEW.tariff_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION '[БП-19] Тариф id=% не знайдено.', NEW.tariff_id;
    END IF;

    IF v_tariff_stype_id <> v_order_stype_id THEN
        RAISE EXCEPTION
            '[БП-19] Вид послуги тарифу id=% (service_type_id=%) не збігається з видом послуги наряду id=% (service_type_id=%).',
            NEW.tariff_id, v_tariff_stype_id, NEW.service_order_id, v_order_stype_id;
    END IF;

    IF v_tariff_wingspan <> v_aircraft_wingspan THEN
        RAISE EXCEPTION
            '[БП-19] Категорія розмаху крила тарифу id=% (%) не відповідає категорії ПС наряду id=% (%).',
            NEW.tariff_id, v_tariff_wingspan, NEW.service_order_id, v_aircraft_wingspan;
    END IF;

    IF v_tariff_currency <> v_invoice_currency THEN
        RAISE EXCEPTION
            '[БП-19] Валюта тарифу id=% (%) не збігається з валютою рахунку id=% (%).',
            NEW.tariff_id, v_tariff_currency, NEW.invoice_id, v_invoice_currency;
    END IF;

    IF v_service_date < v_tariff_valid_from OR v_service_date > v_tariff_valid_to THEN
        RAISE EXCEPTION
            '[БП-19] Тариф id=% (чинний %..%) не діє на дату виконання наряду id=% (%).',
            NEW.tariff_id, v_tariff_valid_from, v_tariff_valid_to, NEW.service_order_id, v_service_date;
    END IF;

    -- БП-17: Перевірка відповідності зафіксованої ціни тарифу та обсягу послуги наряду
    IF NEW.applied_unit_price <> v_tariff_unit_price THEN
        RAISE EXCEPTION
            '[БП-17] Зафіксована ціна applied_unit_price (%) не збігається зі ставкою тарифу id=% (%).',
            NEW.applied_unit_price, NEW.tariff_id, v_tariff_unit_price;
    END IF;

    IF NEW.quantity <> v_order_quantity THEN
        RAISE EXCEPTION
            '[БП-17] Обсяг позиції рахунку quantity (%) не збігається з обсягом наряду id=% (%).',
            NEW.quantity, NEW.service_order_id, v_order_quantity;
    END IF;

    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION fn_trg_validate_invoice_line() IS
    'Тригерна функція валідації статусу наряду, приналежності авіакомпанії та тарифу в позиції рахунку (БП-17, БП-18, БП-19)';

DROP TRIGGER IF EXISTS trg_validate_invoice_line ON invoice_line;
CREATE TRIGGER trg_validate_invoice_line
    BEFORE INSERT OR UPDATE ON invoice_line
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_validate_invoice_line();

-- =============================================================================
-- 9. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР: invoice_line AFTER (БП-16)
-- =============================================================================

-- Автоматичний перерахунок контрольованої денормалізованої суми invoice.total_amount
CREATE OR REPLACE FUNCTION fn_trg_recalc_invoice_total()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        UPDATE invoice i
           SET total_amount = COALESCE((
               SELECT SUM(il.line_amount)
                 FROM invoice_line il
                WHERE il.invoice_id = NEW.invoice_id
           ), 0.00)
         WHERE i.id = NEW.invoice_id;
    END IF;

    IF TG_OP = 'DELETE' OR (TG_OP = 'UPDATE' AND OLD.invoice_id IS DISTINCT FROM NEW.invoice_id) THEN
        UPDATE invoice i
           SET total_amount = COALESCE((
               SELECT SUM(il.line_amount)
                 FROM invoice_line il
                WHERE il.invoice_id = OLD.invoice_id
           ), 0.00)
         WHERE i.id = OLD.invoice_id;
    END IF;

    RETURN NULL;
END;
$$;

COMMENT ON FUNCTION fn_trg_recalc_invoice_total() IS
    'AFTER-тригерна функція автоматичного перерахунку загальної суми рахунку invoice.total_amount (БП-16)';

DROP TRIGGER IF EXISTS trg_recalc_invoice_total ON invoice_line;
CREATE TRIGGER trg_recalc_invoice_total
    AFTER INSERT OR UPDATE OR DELETE ON invoice_line
    FOR EACH ROW
    EXECUTE FUNCTION fn_trg_recalc_invoice_total();

-- =============================================================================
-- 10. ТРИГЕРНА ФУНКЦІЯ ТА ТРИГЕР РІВНЯ ОПЕРАТОРА: invoice_line AFTER STATEMENT (БП-16)
-- =============================================================================

-- Верифікація підсумкової суми invoice.total_amount після завершення оператора на invoice_line
CREATE OR REPLACE FUNCTION fn_trg_verify_invoice_totals_stmt()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_bad_invoice_id BIGINT;
BEGIN
    SELECT i.id
      INTO v_bad_invoice_id
      FROM invoice i
      LEFT JOIN (
          SELECT invoice_id, SUM(line_amount) AS s
            FROM invoice_line
           GROUP BY invoice_id
      ) t ON t.invoice_id = i.id
     WHERE i.total_amount <> COALESCE(t.s, 0.00)
     LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION
            '[БП-16] Порушено цілісність підсумкової суми рахунку id=% після виконання оператора.',
            v_bad_invoice_id;
    END IF;

    RETURN NULL;
END;
$$;

COMMENT ON FUNCTION fn_trg_verify_invoice_totals_stmt() IS
    'Statement-level AFTER-тригерна функція верифікації узгодженості invoice.total_amount із сумою invoice_line (БП-16)';

DROP TRIGGER IF EXISTS trg_verify_invoice_totals_stmt ON invoice_line;
CREATE TRIGGER trg_verify_invoice_totals_stmt
    AFTER INSERT OR UPDATE OR DELETE ON invoice_line
    FOR EACH STATEMENT
    EXECUTE FUNCTION fn_trg_verify_invoice_totals_stmt();
