-- =============================================================================
-- Файл: sql/02_roles_and_grants.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: Ідемпотентне створення 5 системних ролей (db_admin, handling_dispatcher,
--              ramp_supervisor, billing_manager, analytics_viewer) та налаштування
--              матриці прав доступу (REVOKE/GRANT) згідно з Таблицею 3.3 за принципом
--              найменших привілеїв.
-- =============================================================================

-- =============================================================================
-- КРОК 1. ІДЕМПОТЕНТНЕ СТВОРЕННЯ 5 СИСТЕМНИХ РОЛЕЙ
-- УВАГА: Пароль 'coursework_role_dev_pwd' синхронізовано з .env.example для dev-середовища.
-- Перед розгортанням у production-середовищі обов'язково змінити паролі через ALTER ROLE!
-- =============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'db_admin') THEN
        CREATE ROLE db_admin
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            CREATEROLE
            NOINHERIT
            PASSWORD 'coursework_role_dev_pwd';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'handling_dispatcher') THEN
        CREATE ROLE handling_dispatcher
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            PASSWORD 'coursework_role_dev_pwd';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ramp_supervisor') THEN
        CREATE ROLE ramp_supervisor
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            PASSWORD 'coursework_role_dev_pwd';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'billing_manager') THEN
        CREATE ROLE billing_manager
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            PASSWORD 'coursework_role_dev_pwd';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analytics_viewer') THEN
        CREATE ROLE analytics_viewer
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            PASSWORD 'coursework_role_dev_pwd';
    END IF;
END
$$;

-- =============================================================================
-- КРОК 2. ЗАКРИТТЯ PUBLIC ТА БАЗОВІ ПРИВІЛЕЇ РІВНЯ БД І СХЕМИ
-- ВАЖЛИВО: Не виконувати REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC,
-- оскільки у схемі public встановлено операторні функції розширення btree_gist!
-- =============================================================================

REVOKE ALL ON DATABASE airport_ground_handling FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC;

GRANT ALL ON DATABASE airport_ground_handling TO db_admin;
GRANT CONNECT ON DATABASE airport_ground_handling TO
    handling_dispatcher,
    ramp_supervisor,
    billing_manager,
    analytics_viewer;

GRANT ALL ON SCHEMA public TO db_admin;
GRANT USAGE ON SCHEMA public TO
    handling_dispatcher,
    ramp_supervisor,
    billing_manager,
    analytics_viewer;

-- =============================================================================
-- КРОК 3. СКИДАННЯ ПОПЕРЕДНІХ ПРАВ РОЛЕЙ ДЛЯ 100% ІДЕМПОТЕНТНОСТІ
-- =============================================================================

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM
    db_admin,
    handling_dispatcher,
    ramp_supervisor,
    billing_manager,
    analytics_viewer;

REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM
    db_admin,
    handling_dispatcher,
    ramp_supervisor,
    billing_manager,
    analytics_viewer;

-- =============================================================================
-- КРОК 4. МАТРИЦЯ GRANT НА 24 ТАБЛИЦІ (ВІДПОВІДНО ДО ТАБЛИЦІ 3.3)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 4.1 db_admin: повний контроль над усіма таблицями та послідовностями БД
-- -----------------------------------------------------------------------------
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO db_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO db_admin;

-- -----------------------------------------------------------------------------
-- 4.2 handling_dispatcher: операційне планування та диспетчеризація
--     - R: довідники, договори, кадри, техніка, коди затримок
--     - RU(status): stand
--     - CRU: flight_turnaround, service_order, crew_assignment, equipment_assignment, delay_incident
--     - Без доступу: invoice, invoice_line
--     - Без DELETE на будь-які таблиці
-- -----------------------------------------------------------------------------
GRANT SELECT ON
    airline,
    handling_contract,
    aircraft_type,
    aircraft,
    terminal,
    stand_type,
    role,
    employee,
    employee_role,
    service_category,
    service_type,
    service_tariff,
    equipment_type,
    equipment,
    equipment_inspection,
    delay_code
TO handling_dispatcher;

GRANT SELECT ON stand TO handling_dispatcher;
GRANT UPDATE (status) ON stand TO handling_dispatcher;

GRANT SELECT, INSERT, UPDATE ON
    flight_turnaround,
    service_order,
    crew_assignment,
    equipment_assignment,
    delay_incident
TO handling_dispatcher;

-- -----------------------------------------------------------------------------
-- 4.3 ramp_supervisor: керівник зміни на пероні (фіксація фактів виконання робіт)
--     - R: довідники, кадри, стоянки, типи спецтехніки, коди затримок
--     - RU (column-level): flight_turnaround, service_order, crew_assignment,
--                          equipment_assignment, equipment
--     - CR (лише SELECT + INSERT для збереження журналу): equipment_inspection, delay_incident
--     - Без доступу: airline, handling_contract, invoice, invoice_line
--     - Без DELETE на будь-які таблиці
-- -----------------------------------------------------------------------------
GRANT SELECT ON
    aircraft_type,
    aircraft,
    terminal,
    stand_type,
    stand,
    role,
    employee,
    employee_role,
    service_category,
    service_type,
    service_tariff,
    equipment_type,
    delay_code
TO ramp_supervisor;

GRANT SELECT ON flight_turnaround TO ramp_supervisor;
GRANT UPDATE (actual_arrival, actual_departure, status) ON flight_turnaround TO ramp_supervisor;

GRANT SELECT ON service_order TO ramp_supervisor;
GRANT UPDATE (actual_start, actual_end, quantity, status, notes) ON service_order TO ramp_supervisor;

GRANT SELECT ON crew_assignment TO ramp_supervisor;
GRANT UPDATE (started_at, finished_at) ON crew_assignment TO ramp_supervisor;

GRANT SELECT ON equipment_assignment TO ramp_supervisor;
GRANT UPDATE (assigned_from, assigned_to, engine_hours_used) ON equipment_assignment TO ramp_supervisor;

GRANT SELECT ON equipment TO ramp_supervisor;
GRANT UPDATE (status) ON equipment TO ramp_supervisor;

GRANT SELECT, INSERT ON
    equipment_inspection,
    delay_incident
TO ramp_supervisor;

-- -----------------------------------------------------------------------------
-- 4.4 billing_manager: комерційні договори, тарифи та білінг
--     - R: флот, інфраструктура, розвороти, кадри, наряди, спецтехніка, затримки
--     - CRU: airline, handling_contract, service_category, service_type,
--            service_tariff, invoice (без total_amount), invoice_line
--     - Без доступу: equipment_inspection
--     - Без DELETE на будь-які таблиці
-- -----------------------------------------------------------------------------
GRANT SELECT ON
    aircraft_type,
    aircraft,
    terminal,
    stand_type,
    stand,
    flight_turnaround,
    role,
    employee,
    employee_role,
    service_order,
    crew_assignment,
    equipment_assignment,
    equipment_type,
    equipment,
    delay_code,
    delay_incident
TO billing_manager;

GRANT SELECT, INSERT, UPDATE ON
    airline,
    handling_contract,
    service_category,
    service_type,
    service_tariff,
    invoice_line
TO billing_manager;

GRANT SELECT ON invoice TO billing_manager;
GRANT INSERT (id, contract_id, issued_by_id, invoice_number, issue_date, due_date, currency, status)
    ON invoice TO billing_manager;
GRANT UPDATE (contract_id, issued_by_id, invoice_number, issue_date, due_date, currency, status)
    ON invoice TO billing_manager;

-- -----------------------------------------------------------------------------
-- 4.5 analytics_viewer: аналітик (лише читання без персональних кадрових таблиць)
--     - R: 21 операційна, довідникова та фінансова таблиця
--     - Без доступу: role, employee, employee_role
--     - Без прав модифікації та без прав на SEQUENCE
-- -----------------------------------------------------------------------------
GRANT SELECT ON
    airline,
    handling_contract,
    aircraft_type,
    aircraft,
    terminal,
    stand_type,
    stand,
    flight_turnaround,
    service_category,
    service_type,
    service_tariff,
    service_order,
    crew_assignment,
    equipment_assignment,
    equipment_type,
    equipment,
    equipment_inspection,
    delay_code,
    delay_incident,
    invoice,
    invoice_line
TO analytics_viewer;

-- =============================================================================
-- КРОК 5. МАТРИЦЯ GRANT USAGE, SELECT НА ПОСЛІДОВНОСТІ (SEQUENCE)
-- =============================================================================

GRANT USAGE, SELECT ON SEQUENCE
    flight_turnaround_id_seq,
    service_order_id_seq,
    crew_assignment_id_seq,
    equipment_assignment_id_seq,
    delay_incident_id_seq
TO handling_dispatcher;

GRANT USAGE, SELECT ON SEQUENCE
    equipment_inspection_id_seq,
    delay_incident_id_seq
TO ramp_supervisor;

GRANT USAGE, SELECT ON SEQUENCE
    airline_id_seq,
    handling_contract_id_seq,
    service_category_id_seq,
    service_type_id_seq,
    service_tariff_id_seq,
    invoice_id_seq,
    invoice_line_id_seq,
    seq_contract_number,
    seq_invoice_number
TO billing_manager;
