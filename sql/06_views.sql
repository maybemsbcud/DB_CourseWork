-- =============================================================================
-- Файл: sql/06_views.sql
-- Проєкт: База даних наземного обслуговування повітряних суден в аеропорту (Варіант 9)
-- СКБД: PostgreSQL 16
-- Призначення: Ідемпотентне створення 3 представлень (VIEW) та 1 матеріалізованого
--              представлення (MATERIALIZED VIEW), коментарів до них, закриття PUBLIC
--              та налаштування матриці GRANT SELECT.
-- =============================================================================

-- =============================================================================
-- 1. ОПЕРАТИВНЕ ТАБЛО АКТИВНИХ І ЗАПЛАНОВАНИХ РЕЙСІВ (VIEW)
-- =============================================================================

CREATE OR REPLACE VIEW vw_active_turnaround_board AS
SELECT
    ft.id                                              AS turnaround_id,
    al.iata_code                                       AS airline_iata,
    al.name                                            AS airline_name,
    a.registration_number                              AS aircraft_registration,
    at.icao_code                                       AS aircraft_type_icao,
    at.wingspan_category                               AS wingspan_category,
    ft.arrival_flight_number,
    ft.departure_flight_number,
    t.code                                             AS terminal_code,
    s.stand_number,
    ft.scheduled_arrival,
    ft.actual_arrival,
    ft.scheduled_departure,
    ft.actual_departure,
    ft.flight_category,
    ft.status                                          AS turnaround_status,
    COALESCE(ord.total_orders, 0)::BIGINT              AS total_orders,
    COALESCE(ord.completed_orders, 0)::BIGINT          AS completed_orders
  FROM flight_turnaround ft
  JOIN aircraft a ON a.id = ft.aircraft_id
  JOIN airline al ON al.id = a.airline_id
  JOIN aircraft_type at ON at.id = a.aircraft_type_id
  LEFT JOIN stand s ON s.id = ft.stand_id
  LEFT JOIN terminal t ON t.id = s.terminal_id
  LEFT JOIN LATERAL (
      SELECT
          COUNT(*) FILTER (WHERE so.status <> 'Cancelled') AS total_orders,
          COUNT(*) FILTER (WHERE so.status = 'Completed')  AS completed_orders
        FROM service_order so
       WHERE so.turnaround_id = ft.id
  ) ord ON TRUE
 WHERE ft.status IN ('Planned', 'Arrived', 'InProgress', 'Completed')
 ORDER BY ft.scheduled_arrival ASC, ft.id ASC;

COMMENT ON VIEW vw_active_turnaround_board IS
    'Оперативне табло активних і запланованих розворотів ПС із прогресом виконання нарядів (БП-3, БП-4, БП-6)';

-- =============================================================================
-- 2. СТАТУС ТЕХНІЧНОЇ ГОТОВНОСТІ ТА ПОВІРОК СПЕЦТЕХНІКИ GSE (VIEW)
-- =============================================================================

CREATE OR REPLACE VIEW vw_gse_compliance_status AS
WITH latest_inspection AS (
    SELECT DISTINCT ON (ei.equipment_id)
        ei.equipment_id,
        ei.id              AS inspection_id,
        ei.inspection_date,
        ei.valid_until,
        ei.result          AS last_result
      FROM equipment_inspection ei
     ORDER BY ei.equipment_id, ei.valid_until DESC, ei.inspection_date DESC, ei.id DESC
)
SELECT
    eq.id                      AS equipment_id,
    eq.inventory_number,
    et.name                    AS equipment_type_name,
    et.required_permit_category,
    eq.model,
    eq.manufacture_year,
    eq.status                  AS equipment_status,
    li.inspection_id           AS last_inspection_id,
    li.inspection_date         AS last_inspection_date,
    li.valid_until             AS inspection_valid_until,
    li.last_result             AS last_inspection_result,
    CASE
        WHEN li.inspection_id IS NULL THEN 'NoInspection'
        WHEN li.last_result = 'Failed' OR li.valid_until < CURRENT_DATE THEN 'Expired'
        WHEN li.valid_until <= CURRENT_DATE + 30 THEN 'ExpiringSoon'
        ELSE 'Compliant'
    END::VARCHAR(20)           AS compliance_status
  FROM equipment eq
  JOIN equipment_type et ON et.id = eq.equipment_type_id
  LEFT JOIN latest_inspection li ON li.equipment_id = eq.id
 ORDER BY eq.inventory_number ASC;

COMMENT ON VIEW vw_gse_compliance_status IS
    'Стан технічної придатності одиниць GSE за останнім актом повірки (БП-8, БП-10, БП-12)';

-- =============================================================================
-- 3. ЗВЕДЕНА ФІНАНСОВА ВІДОМІСТЬ ЗА ДОГОВОРАМИ АВІАКОМПАНІЙ (VIEW)
-- =============================================================================

CREATE OR REPLACE VIEW vw_airline_billing_summary AS
WITH lines_per_invoice AS (
    SELECT
        il.invoice_id,
        COUNT(*) AS lines_count
      FROM invoice_line il
     GROUP BY il.invoice_id
)
SELECT
    al.id                                                                            AS airline_id,
    al.iata_code                                                                     AS airline_iata,
    al.name                                                                          AS airline_name,
    hc.id                                                                            AS contract_id,
    hc.contract_number,
    hc.status                                                                        AS contract_status,
    hc.valid_from,
    hc.valid_to,
    COUNT(i.id)::BIGINT                                                              AS invoices_count,
    COALESCE(SUM(lpi.lines_count), 0)::BIGINT                                        AS billed_lines_count,
    COALESCE(SUM(i.total_amount) FILTER (WHERE i.status <> 'Cancelled'), 0.00)::NUMERIC(14,2)
                                                                                     AS total_billed_amount,
    COALESCE(SUM(i.total_amount) FILTER (WHERE i.status = 'Paid'), 0.00)::NUMERIC(14,2)
                                                                                     AS paid_amount,
    COALESCE(SUM(i.total_amount) FILTER (WHERE i.status IN ('Issued', 'Overdue')), 0.00)::NUMERIC(14,2)
                                                                                     AS open_balance_amount,
    COALESCE(SUM(i.total_amount) FILTER (WHERE i.status = 'Overdue'), 0.00)::NUMERIC(14,2)
                                                                                     AS overdue_amount
  FROM airline al
  JOIN handling_contract hc ON hc.airline_id = al.id
  LEFT JOIN invoice i ON i.contract_id = hc.id
  LEFT JOIN lines_per_invoice lpi ON lpi.invoice_id = i.id
 GROUP BY
    al.id,
    al.iata_code,
    al.name,
    hc.id,
    hc.contract_number,
    hc.status,
    hc.valid_from,
    hc.valid_to
 ORDER BY al.iata_code ASC, hc.valid_from DESC;

COMMENT ON VIEW vw_airline_billing_summary IS
    'Зведена фінансова відомість за договорами авіакомпаній, виставленими рахунками та дебіторською заборгованістю (БП-2, БП-16, БП-17)';

-- =============================================================================
-- 4. АГРЕГОВАНА АНАЛІТИКА ЗАТРИМОК РЕЙСІВ (MATERIALIZED VIEW)
--    Без жодних персональних/кадрових полів таблиці employee
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_delay_analytics_summary CASCADE;

CREATE MATERIALIZED VIEW mv_delay_analytics_summary AS
SELECT
    date_trunc('month', di.reported_at AT TIME ZONE 'UTC')::DATE AS delay_month,
    al.iata_code                                                 AS airline_iata,
    al.name                                                      AS airline_name,
    COALESCE(t.code, 'UNASSIGNED')                               AS terminal_code,
    dc.iata_code                                                 AS delay_code,
    dc.name                                                      AS delay_reason,
    di.responsible_party,
    COUNT(*)::BIGINT                                             AS incidents_count,
    SUM(di.delay_minutes)::BIGINT                                AS total_delay_minutes,
    ROUND(AVG(di.delay_minutes), 2)::NUMERIC(10,2)               AS avg_delay_minutes
  FROM delay_incident di
  JOIN delay_code dc ON dc.id = di.delay_code_id
  JOIN flight_turnaround ft ON ft.id = di.turnaround_id
  JOIN aircraft a ON a.id = ft.aircraft_id
  JOIN airline al ON al.id = a.airline_id
  LEFT JOIN stand s ON s.id = ft.stand_id
  LEFT JOIN terminal t ON t.id = s.terminal_id
 GROUP BY
    date_trunc('month', di.reported_at AT TIME ZONE 'UTC')::DATE,
    al.iata_code,
    al.name,
    COALESCE(t.code, 'UNASSIGNED'),
    dc.iata_code,
    dc.name,
    di.responsible_party
 ORDER BY delay_month DESC, total_delay_minutes DESC, airline_iata ASC
WITH DATA;

COMMENT ON MATERIALIZED VIEW mv_delay_analytics_summary IS
    'Матеріалізована щомісячна аналітика затримок рейсів за авіакомпаніями, терміналами та кодами IATA (БП-14, БП-15)';

-- =============================================================================
-- 5. ОБМЕЖЕННЯ PUBLIC ТА МАТРИЦЯ GRANT SELECT НА ПРЕДСТАВЛЕННЯ
-- =============================================================================

REVOKE ALL ON TABLE vw_active_turnaround_board FROM PUBLIC;
REVOKE ALL ON TABLE vw_gse_compliance_status FROM PUBLIC;
REVOKE ALL ON TABLE vw_airline_billing_summary FROM PUBLIC;
REVOKE ALL ON TABLE mv_delay_analytics_summary FROM PUBLIC;

REVOKE ALL ON TABLE vw_active_turnaround_board FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON TABLE vw_gse_compliance_status FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON TABLE vw_airline_billing_summary FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
REVOKE ALL ON TABLE mv_delay_analytics_summary FROM db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;

-- 1) vw_active_turnaround_board: усі 5 ролей
GRANT SELECT ON TABLE vw_active_turnaround_board TO
    db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;

-- 2) vw_gse_compliance_status: БЕЗ billing_manager (захист даних equipment_inspection)
GRANT SELECT ON TABLE vw_gse_compliance_status TO
    db_admin, handling_dispatcher, ramp_supervisor, analytics_viewer;

-- 3) vw_airline_billing_summary: БЕЗ handling_dispatcher та ramp_supervisor (захист фінансових даних)
GRANT SELECT ON TABLE vw_airline_billing_summary TO
    db_admin, billing_manager, analytics_viewer;

-- 4) mv_delay_analytics_summary: усі 5 ролей (не містить кадрових даних employee)
GRANT SELECT ON TABLE mv_delay_analytics_summary TO
    db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer;
