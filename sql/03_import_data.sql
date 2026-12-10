-- =============================================================================
-- Файл: sql/03_import_data.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: Ідемпотентний імпорт згенерованих CSV-даних (data/generated/*.csv)
--              через клієнтську команду \copy із синхронізацією всіх 25 SEQUENCE.
-- Запуск: psql -h 127.0.0.1 -p 5433 -U postgres -d airport_ground_handling -v ON_ERROR_STOP=1 -f sql/03_import_data.sql
-- =============================================================================

-- 1. Ідемпотентне очищення всіх 24 таблиць зі скиданням identity-лічильників
TRUNCATE TABLE
    invoice_line,
    invoice,
    delay_incident,
    equipment_assignment,
    crew_assignment,
    service_order,
    equipment_inspection,
    flight_turnaround,
    service_tariff,
    service_type,
    equipment,
    employee_role,
    stand,
    aircraft,
    handling_contract,
    delay_code,
    service_category,
    equipment_type,
    employee,
    role,
    stand_type,
    terminal,
    aircraft_type,
    airline
RESTART IDENTITY CASCADE;

-- 2. Послідовне завантаження 24 таблиць у топологічному порядку (01 -> 24)
\copy airline (id, iata_code, icao_code, name, country, contact_info) FROM 'data/generated/01_airline.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy aircraft_type (id, icao_code, model_name, wingspan_category, mtow_tons, max_passengers, min_turnaround_min) FROM 'data/generated/02_aircraft_type.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy terminal (id, code, name, description) FROM 'data/generated/03_terminal.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy stand_type (id, name) FROM 'data/generated/04_stand_type.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy role (id, name, description) FROM 'data/generated/05_role.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy employee (id, personnel_number, full_name, position, ramp_permit_number, permit_category, permit_valid_until, phone, status) FROM 'data/generated/06_employee.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy equipment_type (id, name, required_permit_category) FROM 'data/generated/07_equipment_type.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy service_category (id, name) FROM 'data/generated/08_service_category.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy delay_code (id, iata_code, name, default_responsible_party) FROM 'data/generated/09_delay_code.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy handling_contract (id, airline_id, contract_number, valid_from, valid_to, payment_terms_days, status) FROM 'data/generated/10_handling_contract.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy aircraft (id, airline_id, aircraft_type_id, registration_number, manufacture_year, status) FROM 'data/generated/11_aircraft.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy stand (id, terminal_id, stand_type_id, stand_number, max_wingspan_category, has_fixed_power, has_fuel_hydrant, status) FROM 'data/generated/12_stand.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy employee_role (employee_id, role_id) FROM 'data/generated/13_employee_role.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy equipment (id, equipment_type_id, inventory_number, model, manufacture_year, status) FROM 'data/generated/14_equipment.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy service_type (id, service_category_id, code, name, measurement_unit, standard_duration_min) FROM 'data/generated/15_service_type.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy service_tariff (id, service_type_id, wingspan_category, unit_price, currency, valid_from, valid_to) FROM 'data/generated/16_service_tariff.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy flight_turnaround (id, aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, actual_arrival, scheduled_departure, actual_departure, flight_category, status) FROM 'data/generated/17_flight_turnaround.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy equipment_inspection (id, equipment_id, inspector_id, inspection_date, valid_until, result, notes) FROM 'data/generated/18_equipment_inspection.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy service_order (id, turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end, actual_start, actual_end, quantity, status, notes) FROM 'data/generated/19_service_order.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy crew_assignment (id, service_order_id, employee_id, assignment_role, started_at, finished_at) FROM 'data/generated/20_crew_assignment.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy equipment_assignment (id, service_order_id, equipment_id, assigned_from, assigned_to, engine_hours_used) FROM 'data/generated/21_equipment_assignment.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy delay_incident (id, turnaround_id, service_order_id, delay_code_id, reported_by_id, delay_minutes, responsible_party, reported_at, description) FROM 'data/generated/22_delay_incident.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy invoice (id, contract_id, issued_by_id, invoice_number, issue_date, due_date, total_amount, currency, status) FROM 'data/generated/23_invoice.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')
\copy invoice_line (id, invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) FROM 'data/generated/24_invoice_line.csv' WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')

-- 3. Синхронізація всіх 23 identity-послідовностей (окрім employee_role зі складеним PK)
SELECT setval(pg_get_serial_sequence('airline', 'id'), COALESCE((SELECT MAX(id) FROM airline), 1), (SELECT COUNT(*) > 0 FROM airline));
SELECT setval(pg_get_serial_sequence('aircraft_type', 'id'), COALESCE((SELECT MAX(id) FROM aircraft_type), 1), (SELECT COUNT(*) > 0 FROM aircraft_type));
SELECT setval(pg_get_serial_sequence('terminal', 'id'), COALESCE((SELECT MAX(id) FROM terminal), 1), (SELECT COUNT(*) > 0 FROM terminal));
SELECT setval(pg_get_serial_sequence('stand_type', 'id'), COALESCE((SELECT MAX(id) FROM stand_type), 1), (SELECT COUNT(*) > 0 FROM stand_type));
SELECT setval(pg_get_serial_sequence('role', 'id'), COALESCE((SELECT MAX(id) FROM role), 1), (SELECT COUNT(*) > 0 FROM role));
SELECT setval(pg_get_serial_sequence('employee', 'id'), COALESCE((SELECT MAX(id) FROM employee), 1), (SELECT COUNT(*) > 0 FROM employee));
SELECT setval(pg_get_serial_sequence('equipment_type', 'id'), COALESCE((SELECT MAX(id) FROM equipment_type), 1), (SELECT COUNT(*) > 0 FROM equipment_type));
SELECT setval(pg_get_serial_sequence('service_category', 'id'), COALESCE((SELECT MAX(id) FROM service_category), 1), (SELECT COUNT(*) > 0 FROM service_category));
SELECT setval(pg_get_serial_sequence('delay_code', 'id'), COALESCE((SELECT MAX(id) FROM delay_code), 1), (SELECT COUNT(*) > 0 FROM delay_code));
SELECT setval(pg_get_serial_sequence('handling_contract', 'id'), COALESCE((SELECT MAX(id) FROM handling_contract), 1), (SELECT COUNT(*) > 0 FROM handling_contract));
SELECT setval(pg_get_serial_sequence('aircraft', 'id'), COALESCE((SELECT MAX(id) FROM aircraft), 1), (SELECT COUNT(*) > 0 FROM aircraft));
SELECT setval(pg_get_serial_sequence('stand', 'id'), COALESCE((SELECT MAX(id) FROM stand), 1), (SELECT COUNT(*) > 0 FROM stand));
SELECT setval(pg_get_serial_sequence('equipment', 'id'), COALESCE((SELECT MAX(id) FROM equipment), 1), (SELECT COUNT(*) > 0 FROM equipment));
SELECT setval(pg_get_serial_sequence('service_type', 'id'), COALESCE((SELECT MAX(id) FROM service_type), 1), (SELECT COUNT(*) > 0 FROM service_type));
SELECT setval(pg_get_serial_sequence('service_tariff', 'id'), COALESCE((SELECT MAX(id) FROM service_tariff), 1), (SELECT COUNT(*) > 0 FROM service_tariff));
SELECT setval(pg_get_serial_sequence('flight_turnaround', 'id'), COALESCE((SELECT MAX(id) FROM flight_turnaround), 1), (SELECT COUNT(*) > 0 FROM flight_turnaround));
SELECT setval(pg_get_serial_sequence('equipment_inspection', 'id'), COALESCE((SELECT MAX(id) FROM equipment_inspection), 1), (SELECT COUNT(*) > 0 FROM equipment_inspection));
SELECT setval(pg_get_serial_sequence('service_order', 'id'), COALESCE((SELECT MAX(id) FROM service_order), 1), (SELECT COUNT(*) > 0 FROM service_order));
SELECT setval(pg_get_serial_sequence('crew_assignment', 'id'), COALESCE((SELECT MAX(id) FROM crew_assignment), 1), (SELECT COUNT(*) > 0 FROM crew_assignment));
SELECT setval(pg_get_serial_sequence('equipment_assignment', 'id'), COALESCE((SELECT MAX(id) FROM equipment_assignment), 1), (SELECT COUNT(*) > 0 FROM equipment_assignment));
SELECT setval(pg_get_serial_sequence('delay_incident', 'id'), COALESCE((SELECT MAX(id) FROM delay_incident), 1), (SELECT COUNT(*) > 0 FROM delay_incident));
SELECT setval(pg_get_serial_sequence('invoice', 'id'), COALESCE((SELECT MAX(id) FROM invoice), 1), (SELECT COUNT(*) > 0 FROM invoice));
SELECT setval(pg_get_serial_sequence('invoice_line', 'id'), COALESCE((SELECT MAX(id) FROM invoice_line), 1), (SELECT COUNT(*) > 0 FROM invoice_line));

-- 4. Синхронізація 2 явних бізнес-послідовностей (разом 25 послідовностей)
SELECT setval(
    'seq_contract_number',
    GREATEST(
        1001,
        COALESCE(
            (SELECT MAX(substring(contract_number FROM '\d+$')::BIGINT)
             FROM handling_contract
             WHERE contract_number ~ '^SGHA-\d{4}-\d+$'),
            1000
        )
    ),
    true
);

SELECT setval(
    'seq_invoice_number',
    GREATEST(
        10001,
        COALESCE(
            (SELECT MAX(substring(invoice_number FROM '\d+$')::BIGINT)
             FROM invoice
             WHERE invoice_number ~ '^INV-\d{4}-\d+$'),
            10000
        )
    ),
    true
);

-- 5. Підсумковий контрольний запит кількості рядків по всіх 24 таблицях
SELECT table_name, row_count
FROM (
    SELECT  1 AS ord, 'airline'              AS table_name, COUNT(*) AS row_count FROM airline
    UNION ALL SELECT  2, 'aircraft_type',        COUNT(*) FROM aircraft_type
    UNION ALL SELECT  3, 'terminal',             COUNT(*) FROM terminal
    UNION ALL SELECT  4, 'stand_type',           COUNT(*) FROM stand_type
    UNION ALL SELECT  5, 'role',                 COUNT(*) FROM role
    UNION ALL SELECT  6, 'employee',             COUNT(*) FROM employee
    UNION ALL SELECT  7, 'equipment_type',       COUNT(*) FROM equipment_type
    UNION ALL SELECT  8, 'service_category',     COUNT(*) FROM service_category
    UNION ALL SELECT  9, 'delay_code',           COUNT(*) FROM delay_code
    UNION ALL SELECT 10, 'handling_contract',    COUNT(*) FROM handling_contract
    UNION ALL SELECT 11, 'aircraft',             COUNT(*) FROM aircraft
    UNION ALL SELECT 12, 'stand',                COUNT(*) FROM stand
    UNION ALL SELECT 13, 'employee_role',        COUNT(*) FROM employee_role
    UNION ALL SELECT 14, 'equipment',            COUNT(*) FROM equipment
    UNION ALL SELECT 15, 'service_type',         COUNT(*) FROM service_type
    UNION ALL SELECT 16, 'service_tariff',       COUNT(*) FROM service_tariff
    UNION ALL SELECT 17, 'flight_turnaround',    COUNT(*) FROM flight_turnaround
    UNION ALL SELECT 18, 'equipment_inspection', COUNT(*) FROM equipment_inspection
    UNION ALL SELECT 19, 'service_order',        COUNT(*) FROM service_order
    UNION ALL SELECT 20, 'crew_assignment',      COUNT(*) FROM crew_assignment
    UNION ALL SELECT 21, 'equipment_assignment', COUNT(*) FROM equipment_assignment
    UNION ALL SELECT 22, 'delay_incident',       COUNT(*) FROM delay_incident
    UNION ALL SELECT 23, 'invoice',              COUNT(*) FROM invoice
    UNION ALL SELECT 24, 'invoice_line',         COUNT(*) FROM invoice_line
    UNION ALL SELECT 99, 'TOTAL',
        (SELECT COUNT(*) FROM airline) + (SELECT COUNT(*) FROM aircraft_type) +
        (SELECT COUNT(*) FROM terminal) + (SELECT COUNT(*) FROM stand_type) +
        (SELECT COUNT(*) FROM role) + (SELECT COUNT(*) FROM employee) +
        (SELECT COUNT(*) FROM equipment_type) + (SELECT COUNT(*) FROM service_category) +
        (SELECT COUNT(*) FROM delay_code) + (SELECT COUNT(*) FROM handling_contract) +
        (SELECT COUNT(*) FROM aircraft) + (SELECT COUNT(*) FROM stand) +
        (SELECT COUNT(*) FROM employee_role) + (SELECT COUNT(*) FROM equipment) +
        (SELECT COUNT(*) FROM service_type) + (SELECT COUNT(*) FROM service_tariff) +
        (SELECT COUNT(*) FROM flight_turnaround) + (SELECT COUNT(*) FROM equipment_inspection) +
        (SELECT COUNT(*) FROM service_order) + (SELECT COUNT(*) FROM crew_assignment) +
        (SELECT COUNT(*) FROM equipment_assignment) + (SELECT COUNT(*) FROM delay_incident) +
        (SELECT COUNT(*) FROM invoice) + (SELECT COUNT(*) FROM invoice_line)
) t
ORDER BY ord;
