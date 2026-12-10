-- =============================================================================
-- Файл: sql/08_indexes_optimization.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: Ідемпотентне створення 9 цільових вторинних індексів (часткових,
--              покривних INCLUDE, складених, FK-покривних та функціональних) для
--              оптимізації оперативних, аналітичних і білінгових запитів (Фаза 8).
-- Важливо: Скрипт має виконуватись під власником таблиць (postgres).
-- =============================================================================

-- 1. Частковий покривний B-Tree індекс для оперативної черги активних нарядів (Q04 / Benchmark #1, БП-6)
CREATE INDEX IF NOT EXISTS idx_service_order_active_turnaround
    ON service_order (planned_start)
    INCLUDE (turnaround_id, service_type_id, status, quantity)
    WHERE status IN ('Planned', 'Assigned', 'InProgress');

-- 2. Частковий складений покривний B-Tree індекс для вибірки виконаних нарядів (Q06, Q14, БП-17)
CREATE INDEX IF NOT EXISTS idx_service_order_completed_cover
    ON service_order (planned_start, service_type_id)
    INCLUDE (turnaround_id, quantity)
    WHERE status = 'Completed';

-- 3. FK-покривний B-Tree індекс для швидкого з'єднання нарядів із візитами ПС (Q03 / Benchmark #5, Q19, vw_active_turnaround_board)
CREATE INDEX IF NOT EXISTS idx_service_order_turnaround_id
    ON service_order (turnaround_id)
    INCLUDE (service_type_id, status, quantity);

-- 4. Складений покривний B-Tree індекс для часової фільтрації візитів ПС (Q03 / Benchmark #5, БП-4, БП-5)
CREATE INDEX IF NOT EXISTS idx_flight_turnaround_sched_arr
    ON flight_turnaround (scheduled_arrival, status)
    INCLUDE (aircraft_id, stand_id, flight_category);

-- 5. FK-складений B-Tree індекс для навігації по історії розворотів конкретного борту (Q01, Q05, Q10)
CREATE INDEX IF NOT EXISTS idx_flight_turnaround_aircraft_id
    ON flight_turnaround (aircraft_id, scheduled_arrival DESC);

-- 6. Складений покривний B-Tree індекс для табеля зайнятості бригад (Q08 / Benchmark #2, Q07, БП-8, БП-9)
CREATE INDEX IF NOT EXISTS idx_crew_assignment_started_at
    ON crew_assignment (started_at, employee_id)
    INCLUDE (service_order_id, finished_at);

-- 7. Складений покривний B-Tree індекс для аналізу утилізації спецтехніки GSE (Q11 / Benchmark #3, fn_equipment_utilization_rate, БП-11)
CREATE INDEX IF NOT EXISTS idx_equipment_assignment_from_equip
    ON equipment_assignment (assigned_from, equipment_id)
    INCLUDE (service_order_id, engine_hours_used);

-- 8. FK-покривний B-Tree індекс для деталізації позицій рахунку-фактури без зайвих звернень до heap (Q16 / Benchmark #4, Q20, vw_airline_billing_summary)
CREATE INDEX IF NOT EXISTS idx_invoice_line_invoice_id_cover
    ON invoice_line (invoice_id)
    INCLUDE (service_order_id, tariff_id, line_amount);

-- 9. Функціональний покривний B-Tree індекс по UTC-даті інциденту затримки для уникнення Seq Scan (fn_airline_delay_stats, Q18, БП-14)
CREATE INDEX IF NOT EXISTS idx_delay_incident_reported_utc_code
    ON delay_incident (((reported_at AT TIME ZONE 'UTC')::DATE), delay_code_id)
    INCLUDE (turnaround_id, delay_minutes, responsible_party);

-- Оновлення статистики планувальника після побудови вторинних індексів
ANALYZE;
