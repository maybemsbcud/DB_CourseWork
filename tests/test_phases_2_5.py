#!/usr/bin/env python3
"""
Integration & compliance test suite for Phases 2-5 of the Airport Ground
Handling PostgreSQL 16 database coursework project.

Covers SPEC Section 5 Acceptance Criteria:
  - 5.1 Phase 2: Docker container health, port 5433, PostgreSQL 16.x, btree_gist
  - 5.2 Phases 3-4: 01_schema.sql idempotency, 24 tables, 30 FKs, 25 sequences,
    SGHA/INV number generation, generated line_amount, CHECK/UNIQUE/EXCLUDE
    constraints (BP-1..BP-17), ON DELETE RESTRICT/CASCADE, and 04_relational_model.md
  - 5.3 Phase 5: 02_roles_and_grants.sql idempotency, 5 roles, PUBLIC lockdown,
    full 5x24 table/column/sequence privilege matrix vs Table 3.3, and SET ROLE
    functional positive/negative tests for all 5 roles.

Zero external pip dependencies; executes SQL via `docker exec` + `psql`.
"""

from __future__ import annotations

import os
import re
import subprocess
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONTAINER_NAME = "airport_gh_postgres"
DB_NAME = "airport_ground_handling"
DB_USER = "postgres"
DB_PASSWORD = "postgres_dev_password_change_me"
DB_PORT = "5433"

ALL_TABLES = [
    "airline",
    "aircraft_type",
    "terminal",
    "stand_type",
    "role",
    "employee",
    "equipment_type",
    "service_category",
    "delay_code",
    "handling_contract",
    "aircraft",
    "stand",
    "employee_role",
    "equipment",
    "service_type",
    "service_tariff",
    "flight_turnaround",
    "equipment_inspection",
    "service_order",
    "crew_assignment",
    "equipment_assignment",
    "delay_incident",
    "invoice",
    "invoice_line",
]

ROLES = [
    "db_admin",
    "handling_dispatcher",
    "ramp_supervisor",
    "billing_manager",
    "analytics_viewer",
]

# Baseline minimal relational graph inserted inside rolled-back transactions
# for constraint and SET ROLE functional tests.
BASE_FIXTURE_SQL = """
INSERT INTO airline (id, iata_code, icao_code, name, country)
VALUES (9001, 'PS', 'AUI', 'Ukraine International', 'Ukraine');

INSERT INTO aircraft_type (id, icao_code, model_name, wingspan_category, mtow_tons, max_passengers, min_turnaround_min)
VALUES (9001, 'B738', 'Boeing 737-800', 'C', 79.01, 189, 45);

INSERT INTO terminal (id, code, name)
VALUES (9001, 'TERM-D', 'Terminal D');

INSERT INTO stand_type (id, name)
VALUES (9001, 'Contact');

INSERT INTO role (id, name)
VALUES (9001, 'Dispatcher'), (9002, 'GSEInspector'), (9003, 'BillingManager');

INSERT INTO employee (id, personnel_number, full_name, position, ramp_permit_number, permit_category, permit_valid_until, status)
VALUES
  (9001, 'EMP-9001', 'Ivanenko Ivan', 'Dispatcher', NULL, NULL, NULL, 'Active'),
  (9002, 'EMP-9002', 'Petrenko Petro', 'Ramp Operator', 'RP-9002', 'L3_TOW', '2028-12-31', 'Active'),
  (9003, 'EMP-9003', 'Sydorenko Oleh', 'GSE Inspector', 'RP-9003', 'L4_FUEL_DEICE', '2028-12-31', 'Active');

INSERT INTO employee_role (employee_id, role_id)
VALUES (9001, 9001), (9003, 9002);

INSERT INTO equipment_type (id, name, required_permit_category)
VALUES (9001, 'Pushback Tractor', 'L3_TOW');

INSERT INTO equipment (id, equipment_type_id, inventory_number, model, manufacture_year, status)
VALUES (9001, 9001, 'GSE-9001', 'Goldhofer AST-2', 2022, 'Serviceable');

INSERT INTO service_category (id, name)
VALUES (9001, 'Ramp Handling');

INSERT INTO service_type (id, service_category_id, code, name, measurement_unit, standard_duration_min)
VALUES (9001, 9001, 'PUSHBACK', 'Aircraft Pushback', 'service', 15);

INSERT INTO service_tariff (id, service_type_id, wingspan_category, unit_price, currency, valid_from, valid_to)
VALUES (9001, 9001, 'C', 250.00, 'USD', '2026-01-01', '2026-12-31');

INSERT INTO delay_code (id, iata_code, name, default_responsible_party)
VALUES (9001, '31', 'Aircraft Documentation Late', 'GroundHandler');

INSERT INTO handling_contract (id, airline_id, valid_from, valid_to, payment_terms_days, status)
VALUES (9001, 9001, '2026-01-01', '2026-12-31', 30, 'Active');

INSERT INTO aircraft (id, airline_id, aircraft_type_id, registration_number, manufacture_year, status)
VALUES (9001, 9001, 9001, 'UR-PSA', 2018, 'Active');

INSERT INTO stand (id, terminal_id, stand_type_id, stand_number, max_wingspan_category, status)
VALUES (9001, 9001, 9001, 'D01', 'C', 'Available'),
       (9002, 9001, 9001, 'D02', 'D', 'Available');

INSERT INTO flight_turnaround (
    id, aircraft_id, stand_id, arrival_flight_number, departure_flight_number,
    scheduled_arrival, scheduled_departure, flight_category, status
)
VALUES (
    9001, 9001, 9001, 'PS101', 'PS102',
    '2026-05-01 08:00:00+00', '2026-05-01 09:00:00+00', 'Scheduled', 'Planned'
);

INSERT INTO service_order (
    id, turnaround_id, service_type_id, dispatcher_id,
    planned_start, planned_end, quantity, status
)
VALUES (
    9001, 9001, 9001, 9001,
    '2026-05-01 08:15:00+00', '2026-05-01 08:30:00+00', 1, 'Completed'
), (
    9002, 9001, 9001, 9001,
    '2026-05-01 08:35:00+00', '2026-05-01 08:50:00+00', 1, 'Planned'
);

INSERT INTO equipment_inspection (id, equipment_id, inspector_id, inspection_date, valid_until, result, notes)
VALUES (9001, 9001, 9003, '2026-01-10', '2027-01-10', 'Passed', 'Baseline inspection');

INSERT INTO delay_incident (id, turnaround_id, service_order_id, delay_code_id, reported_by_id, delay_minutes, responsible_party)
VALUES (9001, 9001, 9002, 9001, 9001, 10, 'GroundHandler');

INSERT INTO invoice (id, contract_id, issued_by_id, issue_date, due_date, total_amount, currency, status)
VALUES (9001, 9001, 9003, '2026-05-02', '2026-06-01', 0, 'USD', 'Draft');
"""


def run_psql(
    sql: str | None = None,
    *,
    file_in_container: str | None = None,
    tuples_only: bool = True,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        "docker",
        "exec",
        "-i",
        CONTAINER_NAME,
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        DB_USER,
        "-d",
        DB_NAME,
    ]
    if tuples_only:
        cmd.extend(["-q", "-A", "-t", "-F", "|"])
    if file_in_container is not None:
        cmd.extend(["-f", file_in_container])
    return subprocess.run(
        cmd,
        input=sql,
        text=True,
        capture_output=True,
        check=False,
    )


def reset_clean_database() -> None:
    res_schema = run_psql(file_in_container="/work/sql/01_schema.sql", tuples_only=False)
    if res_schema.returncode != 0:
        raise RuntimeError(f"Failed to load 01_schema.sql:\n{res_schema.stderr}")
    res_roles = run_psql(file_in_container="/work/sql/02_roles_and_grants.sql", tuples_only=False)
    if res_roles.returncode != 0:
        raise RuntimeError(f"Failed to load 02_roles_and_grants.sql:\n{res_roles.stderr}")


class Phase2EnvironmentTests(unittest.TestCase):
    """Acceptance Criteria 5.1: PostgreSQL 16 Docker environment."""

    def test_5_1_1_container_running_and_healthy(self) -> None:
        res = subprocess.run(
            [
                "docker",
                "inspect",
                "--format={{.State.Status}}|{{.State.Health.Status}}",
                CONTAINER_NAME,
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        status, health = res.stdout.strip().split("|")
        self.assertEqual(status, "running")
        self.assertEqual(health, "healthy")

    def test_5_1_2_port_5433_accepts_connections(self) -> None:
        env = os.environ.copy()
        env["PGPASSWORD"] = DB_PASSWORD
        res = subprocess.run(
            [
                "psql",
                "-h",
                "127.0.0.1",
                "-p",
                DB_PORT,
                "-U",
                DB_USER,
                "-d",
                DB_NAME,
                "-Atc",
                "SELECT current_database();",
            ],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), DB_NAME)

    def test_5_1_3_postgres_16_and_btree_gist(self) -> None:
        res = run_psql(
            "SELECT version();\nCREATE EXTENSION IF NOT EXISTS btree_gist;\n"
            "SELECT extname FROM pg_extension WHERE extname = 'btree_gist';"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        lines = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        self.assertTrue(
            any("PostgreSQL 16." in line for line in lines),
            f"Expected PostgreSQL 16.x in version output, got: {lines}",
        )
        self.assertIn("btree_gist", lines)


class Phase3And4SchemaTests(unittest.TestCase):
    """Acceptance Criteria 5.2: Relational model doc & DDL 01_schema.sql."""

    @classmethod
    def setUpClass(cls) -> None:
        reset_clean_database()

    @classmethod
    def tearDownClass(cls) -> None:
        reset_clean_database()

    def assert_tx_ok(self, body_sql: str, *, with_fixture: bool = True) -> str:
        fixture = BASE_FIXTURE_SQL if with_fixture else ""
        full_sql = f"BEGIN;\n{fixture}\n{body_sql}\nROLLBACK;\n"
        res = run_psql(full_sql)
        self.assertEqual(
            res.returncode,
            0,
            f"Expected SQL transaction to succeed, but failed.\nSTDERR:\n{res.stderr}\nSQL:\n{body_sql}",
        )
        return res.stdout.strip()

    def assert_tx_fails(
        self,
        body_sql: str,
        expected_err_substring: str,
        *,
        with_fixture: bool = True,
    ) -> None:
        fixture = BASE_FIXTURE_SQL if with_fixture else ""
        full_sql = f"BEGIN;\n{fixture}\n{body_sql}\nROLLBACK;\n"
        res = run_psql(full_sql)
        self.assertNotEqual(
            res.returncode,
            0,
            f"Expected SQL to FAIL with '{expected_err_substring}', but it succeeded!\nSQL:\n{body_sql}",
        )
        self.assertIn(
            expected_err_substring.lower(),
            res.stderr.lower(),
            f"Unexpected error message.\nExpected substring: {expected_err_substring}\nActual stderr:\n{res.stderr}",
        )

    def test_5_2_1_schema_idempotency_two_consecutive_runs(self) -> None:
        for run_idx in (1, 2):
            res = run_psql(file_in_container="/work/sql/01_schema.sql", tuples_only=False)
            self.assertEqual(
                res.returncode,
                0,
                f"01_schema.sql run #{run_idx} failed:\n{res.stderr}",
            )
        # Re-apply roles since 01_schema.sql recreates tables & sequences
        res_roles = run_psql(file_in_container="/work/sql/02_roles_and_grants.sql", tuples_only=False)
        self.assertEqual(res_roles.returncode, 0, res_roles.stderr)

    def test_5_2_2_exact_24_tables(self) -> None:
        res = run_psql(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name;"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        tables = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        self.assertEqual(len(tables), 24, f"Expected 24 tables, got {len(tables)}: {tables}")
        self.assertEqual(set(tables), set(ALL_TABLES))

    def test_5_2_3_exact_30_foreign_keys(self) -> None:
        res = run_psql(
            "SELECT count(*) FROM information_schema.table_constraints "
            "WHERE constraint_schema = 'public' AND constraint_type = 'FOREIGN KEY';"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(int(res.stdout.strip()), 30)

    def test_5_2_4_exact_25_sequences_and_number_formats(self) -> None:
        res_pg = run_psql(
            "SELECT sequencename FROM pg_sequences WHERE schemaname = 'public' ORDER BY sequencename;"
        )
        self.assertEqual(res_pg.returncode, 0, res_pg.stderr)
        seq_names = [line.strip() for line in res_pg.stdout.splitlines() if line.strip()]
        self.assertEqual(len(seq_names), 25, f"Expected 25 sequences in pg_sequences, got {len(seq_names)}: {seq_names}")
        self.assertIn("seq_contract_number", seq_names)
        self.assertIn("seq_invoice_number", seq_names)
        expected_id_seqs = {f"{t}_id_seq" for t in ALL_TABLES if t != "employee_role"}
        self.assertEqual(set(seq_names), expected_id_seqs | {"seq_contract_number", "seq_invoice_number"})

        out = self.assert_tx_ok(
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status) "
            "VALUES (9001, '2027-01-01', '2027-12-31', 'Active') RETURNING contract_number;\n"
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date) "
            "VALUES (9001, 9003, '2026-05-03', '2026-06-02') RETURNING invoice_number;"
        )
        lines = [line.strip() for line in out.splitlines() if line.strip()]
        contract_nums = [l for l in lines if l.startswith("SGHA-")]
        invoice_nums = [l for l in lines if l.startswith("INV-")]
        self.assertEqual(len(contract_nums), 1, f"Missing contract_number in output: {lines}")
        self.assertEqual(len(invoice_nums), 1, f"Missing invoice_number in output: {lines}")
        self.assertRegex(contract_nums[0], r"^SGHA-\d{4}-\d{5,}$")
        self.assertRegex(invoice_nums[0], r"^INV-\d{4}-\d{6,}$")

    def test_5_2_5_invoice_line_generated_column(self) -> None:
        res = run_psql(
            "SELECT is_generated, data_type, numeric_precision, numeric_scale "
            "FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'invoice_line' "
            "AND column_name = 'line_amount';"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "ALWAYS|numeric|14|2")

        out = self.assert_tx_ok(
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 3.50, 120.00) RETURNING line_amount;"
        )
        last_line = [l for l in out.splitlines() if l.strip()][-1]
        self.assertEqual(last_line, "420.00")

        self.assert_tx_fails(
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price, line_amount) "
            "VALUES (9001, 9001, 9001, 2, 100, 200);",
            "generated",
        )
        self.assert_tx_fails(
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 2, 100);\n"
            "UPDATE invoice_line SET line_amount = 999.00 WHERE service_order_id = 9001;",
            "generated",
        )

    def test_5_2_6_bp1_airline_and_aircraft_codes(self) -> None:
        # Duplicate IATA
        self.assert_tx_fails(
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('PS', 'XXX', 'Dup IATA', 'UA');",
            "uq_airline_iata_code",
        )
        # Duplicate ICAO
        self.assert_tx_fails(
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('XX', 'AUI', 'Dup ICAO', 'UA');",
            "uq_airline_icao_code",
        )
        # Duplicate aircraft registration
        self.assert_tx_fails(
            "INSERT INTO aircraft (airline_id, aircraft_type_id, registration_number, manufacture_year) "
            "VALUES (9001, 9001, 'UR-PSA', 2020);",
            "uq_aircraft_registration_number",
        )
        # Invalid lowercase IATA
        self.assert_tx_fails(
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('ps', 'TST', 'Bad IATA', 'UA');",
            "chk_airline_iata_code",
        )
        # Invalid numeric ICAO
        self.assert_tx_fails(
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('T1', '123', 'Bad ICAO', 'UA');",
            "chk_airline_icao_code",
        )
        # Invalid short registration
        self.assert_tx_fails(
            "INSERT INTO aircraft (airline_id, aircraft_type_id, registration_number, manufacture_year) "
            "VALUES (9001, 9001, 'AB', 2020);",
            "chk_aircraft_reg_number",
        )

    def test_5_2_6_bp2_handling_contract_dates_and_overlap(self) -> None:
        # valid_to < valid_from -> ERROR
        self.assert_tx_fails(
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status) "
            "VALUES (9001, '2027-05-10', '2027-05-01', 'Draft');",
            "chk_handling_contract_dates",
        )
        # Overlapping Active contract -> ERROR
        self.assert_tx_fails(
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status) "
            "VALUES (9001, '2026-06-01', '2027-03-01', 'Active');",
            "excl_handling_contract_active_overlap",
        )
        # Adjacent contract (2026-12-31 vs 2027-01-01) -> OK
        self.assert_tx_ok(
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status) "
            "VALUES (9001, '2027-01-01', '2027-12-31', 'Active');"
        )
        # Overlapping Expired contract -> OK
        self.assert_tx_ok(
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status) "
            "VALUES (9001, '2026-01-01', '2026-06-30', 'Expired');"
        )

    def test_5_2_6_bp5_turnaround_time_checks(self) -> None:
        # scheduled_departure <= scheduled_arrival
        self.assert_tx_fails(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES (9001, 9002, 'PS201', 'PS202', '2026-05-02 10:00+00', '2026-05-02 10:00+00');",
            "chk_turnaround_scheduled_times",
        )
        # actual_departure < actual_arrival
        self.assert_tx_fails(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure, actual_arrival, actual_departure) "
            "VALUES (9001, 9002, 'PS201', 'PS202', '2026-05-02 10:00+00', '2026-05-02 11:00+00', '2026-05-02 10:20+00', '2026-05-02 10:10+00');",
            "chk_turnaround_actual_times",
        )
        # actual_departure IS NOT NULL while actual_arrival IS NULL
        self.assert_tx_fails(
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure, actual_arrival, actual_departure) "
            "VALUES (9001, 9002, 'PS201', 'PS202', '2026-05-02 10:00+00', '2026-05-02 11:00+00', NULL, '2026-05-02 11:00+00');",
            "chk_turnaround_actual_times",
        )

    def test_5_2_6_bp4_stand_overlap_exclude_and_edge_cases(self) -> None:
        base_visit = (
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, 9002, 'PS301', 'PS302', '2026-05-10 10:00+00', '2026-05-10 11:00+00', 'Planned');\n"
        )
        # Overlap [10:00, 11:00) with [10:30, 11:30) -> ERROR
        self.assert_tx_fails(
            base_visit
            + "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, 9002, 'PS303', 'PS304', '2026-05-10 10:30+00', '2026-05-10 11:30+00', 'Planned');",
            "excl_turnaround_stand_overlap",
        )
        # Adjacent [10:00, 11:00) and [11:00, 12:00) -> OK
        self.assert_tx_ok(
            base_visit
            + "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, 9002, 'PS303', 'PS304', '2026-05-10 11:00+00', '2026-05-10 12:00+00', 'Planned');"
        )
        # Overlap with Cancelled -> OK
        self.assert_tx_ok(
            base_visit
            + "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, 9002, 'PS305', 'PS306', '2026-05-10 10:15+00', '2026-05-10 10:45+00', 'Cancelled');"
        )
        # Overlap with stand_id IS NULL -> OK
        self.assert_tx_ok(
            base_visit
            + "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, NULL, 'PS307', 'PS308', '2026-05-10 10:15+00', '2026-05-10 10:45+00', 'Planned');"
        )
        # Late arrival: actual_arrival > scheduled_departure while actual_departure IS NULL -> OK (must not crash!)
        late_visit = (
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, actual_arrival, scheduled_departure, actual_departure, status) "
            "VALUES (9001, 9002, 'PS309', 'PS310', '2026-05-10 10:00+00', '2026-05-10 12:30+00', "
            "'2026-05-10 11:00+00', NULL, 'Arrived');\n"
        )
        self.assert_tx_ok(late_visit)
        # Extended occupancy [10:00, 12:30) conflicts with [11:30, 12:45), but allows adjacent [12:30, 13:30)
        self.assert_tx_fails(
            late_visit
            + "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, 9002, 'PS311', 'PS312', '2026-05-10 11:30+00', '2026-05-10 12:45+00', 'Planned');",
            "excl_turnaround_stand_overlap",
        )
        self.assert_tx_ok(
            late_visit
            + "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, "
            "scheduled_arrival, scheduled_departure, status) "
            "VALUES (9001, 9002, 'PS311', 'PS312', '2026-05-10 12:30+00', '2026-05-10 13:30+00', 'Planned');"
        )

    def test_5_2_6_bp6_service_order_checks(self) -> None:
        self.assert_tx_fails(
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end, quantity) "
            "VALUES (9001, 9001, 9001, '2026-05-01 08:15+00', '2026-05-01 08:30+00', 0);",
            "chk_service_order_quantity",
        )
        self.assert_tx_fails(
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end) "
            "VALUES (9001, 9001, 9001, '2026-05-01 08:30+00', '2026-05-01 08:15+00');",
            "chk_service_order_planned_times",
        )
        self.assert_tx_fails(
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end, actual_start, actual_end) "
            "VALUES (9001, 9001, 9001, '2026-05-01 08:15+00', '2026-05-01 08:30+00', '2026-05-01 08:25+00', '2026-05-01 08:20+00');",
            "chk_service_order_actual_times",
        )

    def test_5_2_6_bp8_employee_permit_consistency(self) -> None:
        self.assert_tx_fails(
            "INSERT INTO employee (personnel_number, full_name, position, ramp_permit_number, permit_category, permit_valid_until) "
            "VALUES ('EMP-X1', 'Test User', 'Operator', 'RP-X1', NULL, '2027-01-01');",
            "chk_employee_permit_consistency",
        )
        self.assert_tx_fails(
            "INSERT INTO employee (personnel_number, full_name, position, ramp_permit_number, permit_category, permit_valid_until) "
            "VALUES ('EMP-X2', 'Test User', 'Operator', 'RP-X2', 'L1_RAMP', NULL);",
            "chk_employee_permit_consistency",
        )
        self.assert_tx_fails(
            "INSERT INTO employee (personnel_number, full_name, position, ramp_permit_number, permit_category, permit_valid_until) "
            "VALUES ('EMP-X3', 'Test User', 'Operator', NULL, 'L1_RAMP', NULL);",
            "chk_employee_permit_consistency",
        )

    def test_5_2_6_bp9_crew_assignment_overlap_and_adjacent(self) -> None:
        first = (
            "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (9001, 9002, 'Operator', '2026-05-01 10:00+00', '2026-05-01 11:00+00');\n"
        )
        # Overlap -> ERROR
        self.assert_tx_fails(
            first
            + "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (9002, 9002, 'Operator', '2026-05-01 10:30+00', '2026-05-01 11:30+00');",
            "excl_crew_assignment_overlap",
        )
        # Adjacent [10:00, 11:00) and [11:00, 12:00) -> OK
        self.assert_tx_ok(
            first
            + "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (9002, 9002, 'Operator', '2026-05-01 11:00+00', '2026-05-01 12:00+00');"
        )
        # finished_at <= started_at -> ERROR
        self.assert_tx_fails(
            "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (9001, 9002, 'Operator', '2026-05-01 10:00+00', '2026-05-01 10:00+00');",
            "chk_crew_assignment_times",
        )

    def test_5_2_6_bp11_equipment_assignment_overlap_and_hours(self) -> None:
        first = (
            "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to, engine_hours_used) "
            "VALUES (9001, 9001, '2026-05-01 10:00+00', '2026-05-01 11:00+00', 1.0);\n"
        )
        # Overlap -> ERROR
        self.assert_tx_fails(
            first
            + "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to, engine_hours_used) "
            "VALUES (9002, 9001, '2026-05-01 10:30+00', '2026-05-01 11:30+00', 1.0);",
            "excl_equipment_assignment_overlap",
        )
        # Adjacent -> OK
        self.assert_tx_ok(
            first
            + "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to, engine_hours_used) "
            "VALUES (9002, 9001, '2026-05-01 11:00+00', '2026-05-01 12:00+00', 0.5);"
        )
        # Negative engine_hours_used -> ERROR
        self.assert_tx_fails(
            "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to, engine_hours_used) "
            "VALUES (9001, 9001, '2026-05-01 10:00+00', '2026-05-01 11:00+00', -0.1);",
            "chk_equipment_assignment_engine_hours",
        )

    def test_5_2_6_bp12_equipment_inspection_dates(self) -> None:
        self.assert_tx_fails(
            "INSERT INTO equipment_inspection (equipment_id, inspector_id, inspection_date, valid_until, result) "
            "VALUES (9001, 9003, '2026-06-01', '2026-06-01', 'Passed');",
            "chk_equipment_inspection_dates",
        )

    def test_5_2_6_bp13_service_tariff_price_and_open_overlap(self) -> None:
        # unit_price <= 0 -> ERROR
        self.assert_tx_fails(
            "INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, valid_from, valid_to) "
            "VALUES (9001, 'D', 0.00, '2026-01-01', '2026-12-31');",
            "chk_service_tariff_unit_price",
        )
        # valid_to < valid_from -> ERROR
        self.assert_tx_fails(
            "INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, valid_from, valid_to) "
            "VALUES (9001, 'D', 100.00, '2026-05-10', '2026-05-01');",
            "chk_service_tariff_dates",
        )
        # Open-ended [2026-01-01, NULL] vs [2026-06-01, 2026-12-31] for same (service_type_id, wingspan_category) -> ERROR
        self.assert_tx_fails(
            "INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, valid_from, valid_to) "
            "VALUES (9001, 'E', 400.00, '2026-01-01', NULL);\n"
            "INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, valid_from, valid_to) "
            "VALUES (9001, 'E', 420.00, '2026-06-01', '2026-12-31');",
            "excl_service_tariff_overlap",
        )
        # Different wingspan_category ('C' vs 'E') in same period -> OK
        self.assert_tx_ok(
            "INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, valid_from, valid_to) "
            "VALUES (9001, 'E', 400.00, '2026-01-01', '2026-12-31');"
        )

    def test_5_2_6_bp14_bp16_bp17_delay_invoice_and_lines(self) -> None:
        # BP-14: delay_minutes <= 0
        self.assert_tx_fails(
            "INSERT INTO delay_incident (turnaround_id, delay_code_id, reported_by_id, delay_minutes, responsible_party) "
            "VALUES (9001, 9001, 9001, 0, 'GroundHandler');",
            "chk_delay_incident_minutes",
        )
        # BP-16: invoice.due_date < issue_date
        self.assert_tx_fails(
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date) "
            "VALUES (9001, 9003, '2026-05-10', '2026-05-09');",
            "chk_invoice_due_date",
        )
        # BP-17: duplicate service_order_id across invoice_line
        self.assert_tx_fails(
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 1, 250.00);\n"
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 1, 250.00);",
            "uq_invoice_line_service_order",
        )

    def test_5_2_7_on_delete_restrict_vs_cascade(self) -> None:
        # RESTRICT: airline referenced by handling_contract/aircraft
        self.assert_tx_fails(
            "DELETE FROM airline WHERE id = 9001;",
            "violates foreign key constraint",
        )
        # RESTRICT: equipment referenced by equipment_inspection
        self.assert_tx_fails(
            "DELETE FROM equipment WHERE id = 9001;",
            "violates foreign key constraint",
        )
        # RESTRICT: service_order referenced by invoice_line cannot be deleted
        self.assert_tx_fails(
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 1, 250.00);\n"
            "DELETE FROM service_order WHERE id = 9001;",
            "violates foreign key constraint",
        )
        # CASCADE: unused service_order (no invoice_line/delay_incident) deletes crew_assignment & equipment_assignment
        out = self.assert_tx_ok(
            "INSERT INTO service_order (id, turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end) "
            "VALUES (9099, 9001, 9001, 9001, '2026-05-01 08:40+00', '2026-05-01 08:55+00');\n"
            "INSERT INTO crew_assignment (service_order_id, employee_id, assignment_role, started_at, finished_at) "
            "VALUES (9099, 9002, 'Operator', '2026-05-01 08:40+00', '2026-05-01 08:55+00');\n"
            "INSERT INTO equipment_assignment (service_order_id, equipment_id, assigned_from, assigned_to) "
            "VALUES (9099, 9001, '2026-05-01 08:40+00', '2026-05-01 08:55+00');\n"
            "DELETE FROM service_order WHERE id = 9099;\n"
            "SELECT (SELECT count(*) FROM crew_assignment WHERE service_order_id = 9099) + "
            "(SELECT count(*) FROM equipment_assignment WHERE service_order_id = 9099);"
        )
        last_line = [l for l in out.splitlines() if l.strip()][-1]
        self.assertEqual(last_line, "0")
        # CASCADE: invoice -> invoice_line
        inv_out = self.assert_tx_ok(
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 1, 250.00);\n"
            "DELETE FROM invoice WHERE id = 9001;\n"
            "SELECT count(*) FROM invoice_line WHERE invoice_id = 9001;"
        )
        self.assertEqual([l for l in inv_out.splitlines() if l.strip()][-1], "0")

    def test_5_2_8_docs_04_relational_model_audit(self) -> None:
        doc_path = PROJECT_ROOT / "docs" / "04_relational_model.md"
        self.assertTrue(doc_path.is_file(), f"Missing {doc_path}")
        content = doc_path.read_text(encoding="utf-8")

        self.assertNotIn("`", content, "Found prohibited backticks in docs/04_relational_model.md")
        self.assertNotIn("**", content, "Found prohibited '**' in docs/04_relational_model.md")
        self.assertNotIn("—", content, "Found prohibited em-dash '—' in docs/04_relational_model.md")

        self.assertIn("# 4 РЕЛЯЦІЙНА МОДЕЛЬ БАЗИ ДАНИХ", content)
        self.assertIn("## 4.4 Доведення відповідності третій нормальній формі (3НФ)", content)
        self.assertIn("### Висновки до розділу 4", content)

        for idx in range(1, 27):
            self.assertRegex(
                content,
                rf"(?m)^Таблиця 4\.{idx}\b",
                f"Missing 'Таблиця 4.{idx}' in docs/04_relational_model.md",
            )

        res = run_psql(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name;"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        pg_tables = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        for table_name in pg_tables:
            self.assertRegex(
                content,
                rf"\b{re.escape(table_name)}\b",
                f"Table '{table_name}' from PostgreSQL not found in docs/04_relational_model.md",
            )


class Phase5RolesAndGrantsTests(unittest.TestCase):
    """Acceptance Criteria 5.3: Roles, PUBLIC lockdown, privilege matrix, SET ROLE tests."""

    @classmethod
    def setUpClass(cls) -> None:
        reset_clean_database()

    @classmethod
    def tearDownClass(cls) -> None:
        reset_clean_database()

    def assert_role_ok(self, role_name: str, body_sql: str) -> str:
        full_sql = (
            "BEGIN;\n"
            f"{BASE_FIXTURE_SQL}\n"
            f"SET LOCAL ROLE {role_name};\n"
            f"{body_sql}\n"
            "RESET ROLE;\n"
            "ROLLBACK;\n"
        )
        res = run_psql(full_sql)
        self.assertEqual(
            res.returncode,
            0,
            f"Expected role '{role_name}' SQL to succeed, but failed.\nSTDERR:\n{res.stderr}\nSQL:\n{body_sql}",
        )
        return res.stdout.strip()

    def assert_role_denied(self, role_name: str, body_sql: str) -> None:
        full_sql = (
            "BEGIN;\n"
            f"{BASE_FIXTURE_SQL}\n"
            f"SET LOCAL ROLE {role_name};\n"
            f"{body_sql}\n"
            "RESET ROLE;\n"
            "ROLLBACK;\n"
        )
        res = run_psql(full_sql)
        self.assertNotEqual(
            res.returncode,
            0,
            f"Expected role '{role_name}' to receive permission denied, but succeeded!\nSQL:\n{body_sql}",
        )
        self.assertIn(
            "permission denied",
            res.stderr.lower(),
            f"Expected 'permission denied' for role '{role_name}', got:\n{res.stderr}",
        )

    def test_5_3_1_roles_script_idempotency_two_runs(self) -> None:
        for run_idx in (1, 2):
            res = run_psql(file_in_container="/work/sql/02_roles_and_grants.sql", tuples_only=False)
            self.assertEqual(
                res.returncode,
                0,
                f"02_roles_and_grants.sql run #{run_idx} failed:\n{res.stderr}",
            )

    def test_5_3_2_five_roles_exist_and_public_locked_down(self) -> None:
        res_roles = run_psql(
            "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolcanlogin "
            "FROM pg_roles WHERE rolname IN "
            "('db_admin','handling_dispatcher','ramp_supervisor','billing_manager','analytics_viewer') "
            "ORDER BY rolname;"
        )
        self.assertEqual(res_roles.returncode, 0, res_roles.stderr)
        parsed = {}
        for line in res_roles.stdout.splitlines():
            if not line.strip():
                continue
            name, rsuper, rcreatedb, rcreaterole, rlogin = line.split("|")
            parsed[name] = (rsuper, rcreatedb, rcreaterole, rlogin)
        self.assertEqual(set(parsed.keys()), set(ROLES))
        self.assertEqual(parsed["db_admin"], ("f", "f", "t", "t"))
        for r in ("handling_dispatcher", "ramp_supervisor", "billing_manager", "analytics_viewer"):
            self.assertEqual(parsed[r], ("f", "f", "f", "t"))

        # Check PUBLIC privileges on database, schema public, tables, sequences
        res_pub = run_psql(
            "SELECT "
            "has_database_privilege('public', current_database(), 'CONNECT'), "
            "has_database_privilege('public', current_database(), 'CREATE'), "
            "has_database_privilege('public', current_database(), 'TEMP'), "
            "has_schema_privilege('public', 'public', 'USAGE'), "
            "has_schema_privilege('public', 'public', 'CREATE'), "
            "(SELECT count(*) FROM information_schema.role_table_grants WHERE grantee = 'PUBLIC' AND table_schema = 'public'), "
            "(SELECT count(*) FROM information_schema.role_usage_grants WHERE grantee = 'PUBLIC' AND object_schema = 'public');"
        )
        self.assertEqual(res_pub.returncode, 0, res_pub.stderr)
        self.assertEqual(res_pub.stdout.strip(), "f|f|f|f|f|0|0")

    def test_5_3_3_exact_table_column_sequence_privilege_matrix(self) -> None:
        # Query table-level privileges
        res_tbl = run_psql(
            "SELECT grantee, table_name, privilege_type "
            "FROM information_schema.role_table_grants "
            "WHERE table_schema = 'public' "
            "AND grantee IN ('db_admin','handling_dispatcher','ramp_supervisor','billing_manager','analytics_viewer') "
            "ORDER BY grantee, table_name, privilege_type;"
        )
        self.assertEqual(res_tbl.returncode, 0, res_tbl.stderr)
        table_privs: dict[tuple[str, str], set[str]] = {}
        for line in res_tbl.stdout.splitlines():
            if not line.strip():
                continue
            g, t, p = line.split("|")
            table_privs.setdefault((g, t), set()).add(p)

        # Query column-level privileges (excluding those implied by table-level privileges)
        res_col = run_psql(
            "SELECT grantee, table_name, column_name, privilege_type "
            "FROM information_schema.role_column_grants "
            "WHERE table_schema = 'public' "
            "AND grantee IN ('db_admin','handling_dispatcher','ramp_supervisor','billing_manager','analytics_viewer') "
            "ORDER BY grantee, table_name, privilege_type, column_name;"
        )
        self.assertEqual(res_col.returncode, 0, res_col.stderr)
        col_updates: dict[tuple[str, str], set[str]] = {}
        col_inserts: dict[tuple[str, str], set[str]] = {}
        for line in res_col.stdout.splitlines():
            if not line.strip():
                continue
            g, t, c, p = line.split("|")
            if p == "UPDATE" and "UPDATE" not in table_privs.get((g, t), set()):
                col_updates.setdefault((g, t), set()).add(c)
            elif p == "INSERT" and "INSERT" not in table_privs.get((g, t), set()):
                col_inserts.setdefault((g, t), set()).add(c)

        # Verify db_admin has full CRUD on all 24 tables
        for tbl in ALL_TABLES:
            privs = table_privs.get(("db_admin", tbl), set())
            self.assertTrue(
                {"SELECT", "INSERT", "UPDATE", "DELETE"}.issubset(privs),
                f"db_admin missing CRUD on {tbl}: {privs}",
            )

        # Expected matrix for the remaining 4 roles (1-to-1 with Table 3.3 & SPEC 3.5)
        expected_table: dict[str, dict[str, set[str]]] = {
            "handling_dispatcher": {
                **{
                    t: {"SELECT"}
                    for t in (
                        "airline", "handling_contract", "aircraft_type", "aircraft",
                        "terminal", "stand_type", "role", "employee", "employee_role",
                        "service_category", "service_type", "service_tariff",
                        "equipment_type", "equipment", "equipment_inspection", "delay_code",
                        "stand",
                    )
                },
                **{
                    t: {"SELECT", "INSERT", "UPDATE"}
                    for t in (
                        "flight_turnaround", "service_order", "crew_assignment",
                        "equipment_assignment", "delay_incident",
                    )
                },
                "invoice": set(),
                "invoice_line": set(),
            },
            "ramp_supervisor": {
                **{
                    t: {"SELECT"}
                    for t in (
                        "aircraft_type", "aircraft", "terminal", "stand_type", "stand",
                        "role", "employee", "employee_role", "service_category",
                        "service_type", "service_tariff", "equipment_type", "delay_code",
                        "flight_turnaround", "service_order", "crew_assignment",
                        "equipment_assignment", "equipment",
                    )
                },
                "equipment_inspection": {"SELECT", "INSERT"},
                "delay_incident": {"SELECT", "INSERT"},
                "airline": set(),
                "handling_contract": set(),
                "invoice": set(),
                "invoice_line": set(),
            },
            "billing_manager": {
                **{
                    t: {"SELECT"}
                    for t in (
                        "aircraft_type", "aircraft", "terminal", "stand_type", "stand",
                        "flight_turnaround", "role", "employee", "employee_role",
                        "service_order", "crew_assignment", "equipment_assignment",
                        "equipment_type", "equipment", "delay_code", "delay_incident",
                    )
                },
                **{
                    t: {"SELECT", "INSERT", "UPDATE"}
                    for t in (
                        "airline", "handling_contract", "service_category",
                        "service_type", "service_tariff", "invoice_line",
                    )
                },
                "invoice": {"SELECT"},
                "equipment_inspection": set(),
            },
            "analytics_viewer": {
                **{
                    t: {"SELECT"}
                    for t in ALL_TABLES
                    if t not in ("role", "employee", "employee_role")
                },
                "role": set(),
                "employee": set(),
                "employee_role": set(),
            },
        }

        expected_col_updates: dict[tuple[str, str], set[str]] = {
            ("handling_dispatcher", "stand"): {"status"},
            ("ramp_supervisor", "flight_turnaround"): {"actual_arrival", "actual_departure", "status"},
            ("ramp_supervisor", "service_order"): {"actual_start", "actual_end", "quantity", "status", "notes"},
            ("ramp_supervisor", "crew_assignment"): {"started_at", "finished_at"},
            ("ramp_supervisor", "equipment_assignment"): {"assigned_from", "assigned_to", "engine_hours_used"},
            ("ramp_supervisor", "equipment"): {"status"},
            ("billing_manager", "invoice"): {
                "contract_id", "issued_by_id", "invoice_number",
                "issue_date", "due_date", "currency", "status",
            },
        }
        expected_col_inserts: dict[tuple[str, str], set[str]] = {
            ("billing_manager", "invoice"): {
                "id", "contract_id", "issued_by_id", "invoice_number",
                "issue_date", "due_date", "currency", "status",
            },
        }

        for role_name, tbl_map in expected_table.items():
            self.assertEqual(set(tbl_map.keys()), set(ALL_TABLES))
            for tbl in ALL_TABLES:
                actual_privs = table_privs.get((role_name, tbl), set())
                self.assertEqual(
                    actual_privs,
                    tbl_map[tbl],
                    f"Table privilege mismatch for ({role_name}, {tbl}): expected {tbl_map[tbl]}, got {actual_privs}",
                )
                actual_cols = col_updates.get((role_name, tbl), set())
                expected_cols = expected_col_updates.get((role_name, tbl), set())
                self.assertEqual(
                    actual_cols,
                    expected_cols,
                    f"Column UPDATE mismatch for ({role_name}, {tbl}): expected {expected_cols}, got {actual_cols}",
                )
                actual_ins_cols = col_inserts.get((role_name, tbl), set())
                expected_ins_cols = expected_col_inserts.get((role_name, tbl), set())
                self.assertEqual(
                    actual_ins_cols,
                    expected_ins_cols,
                    f"Column INSERT mismatch for ({role_name}, {tbl}): expected {expected_ins_cols}, got {actual_ins_cols}",
                )

        # Verify sequence privileges
        res_seq = run_psql(
            "SELECT s.sequencename, r.rolname "
            "FROM pg_sequences s CROSS JOIN pg_roles r "
            "WHERE s.schemaname = 'public' "
            "AND r.rolname IN ('db_admin','handling_dispatcher','ramp_supervisor','billing_manager','analytics_viewer') "
            "AND has_sequence_privilege(r.rolname, format('%I.%I', s.schemaname, s.sequencename), 'USAGE') "
            "ORDER BY r.rolname, s.sequencename;"
        )
        self.assertEqual(res_seq.returncode, 0, res_seq.stderr)
        seq_grants: dict[str, set[str]] = {r: set() for r in ROLES}
        for line in res_seq.stdout.splitlines():
            if not line.strip():
                continue
            seq_name, role_name = line.split("|")
            seq_grants[role_name].add(seq_name)

        self.assertEqual(len(seq_grants["db_admin"]), 25)
        self.assertEqual(
            seq_grants["handling_dispatcher"],
            {
                "flight_turnaround_id_seq",
                "service_order_id_seq",
                "crew_assignment_id_seq",
                "equipment_assignment_id_seq",
                "delay_incident_id_seq",
            },
        )
        self.assertEqual(
            seq_grants["ramp_supervisor"],
            {"equipment_inspection_id_seq", "delay_incident_id_seq"},
        )
        self.assertEqual(
            seq_grants["billing_manager"],
            {
                "airline_id_seq",
                "handling_contract_id_seq",
                "service_category_id_seq",
                "service_type_id_seq",
                "service_tariff_id_seq",
                "invoice_id_seq",
                "invoice_line_id_seq",
                "seq_contract_number",
                "seq_invoice_number",
            },
        )
        self.assertEqual(seq_grants["analytics_viewer"], set())

    def test_5_3_4_functional_db_admin(self) -> None:
        out = self.assert_role_ok(
            "db_admin",
            "SELECT count(*) FROM invoice;\n"
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('LH', 'DLH', 'Lufthansa', 'Germany');\n"
            "UPDATE airline SET country = 'DE' WHERE iata_code = 'LH';\n"
            "DELETE FROM airline WHERE iata_code = 'LH';\n"
            "CREATE TABLE temp_admin_check (id INT);\n"
            "DROP TABLE temp_admin_check;\n"
            "SELECT 'ADMIN_OK';",
        )
        self.assertIn("ADMIN_OK", out)

    def test_5_3_4_functional_handling_dispatcher(self) -> None:
        # Positive
        self.assert_role_ok(
            "handling_dispatcher",
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES (9001, 9002, 'PS401', 'PS402', '2026-05-05 10:00+00', '2026-05-05 11:00+00');\n"
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end) "
            "VALUES (9001, 9001, 9001, '2026-05-01 08:40+00', '2026-05-01 08:55+00');\n"
            "INSERT INTO delay_incident (turnaround_id, delay_code_id, reported_by_id, delay_minutes, responsible_party) "
            "VALUES (9001, 9001, 9001, 15, 'GroundHandler');\n"
            "UPDATE stand SET status = 'Maintenance' WHERE id = 9002;",
        )
        # Negative
        self.assert_role_denied("handling_dispatcher", "SELECT * FROM invoice;")
        self.assert_role_denied("handling_dispatcher", "SELECT * FROM invoice_line;")
        self.assert_role_denied(
            "handling_dispatcher",
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to) VALUES (9001, '2027-01-01', '2027-12-31');",
        )
        self.assert_role_denied(
            "handling_dispatcher",
            "INSERT INTO equipment_inspection (equipment_id, inspector_id, inspection_date, valid_until, result) "
            "VALUES (9001, 9003, '2026-05-01', '2027-05-01', 'Passed');",
        )
        self.assert_role_denied("handling_dispatcher", "DELETE FROM flight_turnaround WHERE id = 9001;")
        self.assert_role_denied(
            "handling_dispatcher",
            "UPDATE stand SET max_wingspan_category = 'F' WHERE id = 9002;",
        )

    def test_5_3_4_functional_ramp_supervisor(self) -> None:
        # Positive
        self.assert_role_ok(
            "ramp_supervisor",
            "SELECT count(*) FROM equipment_type;\n"
            "SELECT count(*) FROM equipment;\n"
            "UPDATE equipment SET status = 'UnderRepair' WHERE id = 9001;\n"
            "UPDATE flight_turnaround SET actual_arrival = '2026-05-01 08:02+00', status = 'Arrived' WHERE id = 9001;\n"
            "UPDATE service_order SET actual_start = '2026-05-01 08:36+00', actual_end = '2026-05-01 08:49+00', status = 'Completed' WHERE id = 9002;\n"
            "INSERT INTO equipment_inspection (equipment_id, inspector_id, inspection_date, valid_until, result) "
            "VALUES (9001, 9003, '2026-05-01', '2027-05-01', 'Passed');\n"
            "INSERT INTO delay_incident (turnaround_id, delay_code_id, reported_by_id, delay_minutes, responsible_party) "
            "VALUES (9001, 9001, 9002, 20, 'GroundHandler');",
        )
        # Negative
        self.assert_role_denied(
            "ramp_supervisor",
            "UPDATE flight_turnaround SET stand_id = 9002 WHERE id = 9001;",
        )
        self.assert_role_denied(
            "ramp_supervisor",
            "INSERT INTO equipment_type (name, required_permit_category) VALUES ('Loader', 'L2_GSE');",
        )
        self.assert_role_denied(
            "ramp_supervisor",
            "UPDATE equipment_type SET name = 'Changed' WHERE id = 9001;",
        )
        self.assert_role_denied("ramp_supervisor", "DELETE FROM equipment_type WHERE id = 9001;")
        self.assert_role_denied("ramp_supervisor", "UPDATE equipment SET model = 'Tampered' WHERE id = 9001;")
        self.assert_role_denied(
            "ramp_supervisor",
            "UPDATE equipment_inspection SET notes = 'Tampered' WHERE id = 9001;",
        )
        self.assert_role_denied(
            "ramp_supervisor",
            "UPDATE delay_incident SET description = 'Tampered' WHERE id = 9001;",
        )
        self.assert_role_denied("ramp_supervisor", "SELECT * FROM airline;")
        self.assert_role_denied("ramp_supervisor", "SELECT * FROM handling_contract;")
        self.assert_role_denied("ramp_supervisor", "SELECT * FROM invoice;")
        self.assert_role_denied("ramp_supervisor", "SELECT * FROM invoice_line;")
        self.assert_role_denied("ramp_supervisor", "DELETE FROM delay_incident WHERE id = 9001;")

    def test_5_3_4_functional_billing_manager(self) -> None:
        # Positive
        out = self.assert_role_ok(
            "billing_manager",
            "INSERT INTO handling_contract (airline_id, valid_from, valid_to, status) "
            "VALUES (9001, '2027-01-01', '2027-12-31', 'Active') RETURNING contract_number;\n"
            "UPDATE handling_contract SET payment_terms_days = 45 WHERE id = 9001;\n"
            "INSERT INTO service_tariff (service_type_id, wingspan_category, unit_price, valid_from, valid_to) "
            "VALUES (9001, 'D', 320.00, '2026-01-01', '2026-12-31');\n"
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date) "
            "VALUES (9001, 9003, '2026-05-05', '2026-06-04') RETURNING invoice_number;\n"
            "INSERT INTO invoice_line (invoice_id, service_order_id, tariff_id, quantity, applied_unit_price) "
            "VALUES (9001, 9001, 9001, 1, 250.00);\n"
            "SELECT count(*) FROM service_order;\n"
            "SELECT count(*) FROM flight_turnaround;",
        )
        self.assertRegex(out, r"SGHA-\d{4}-\d{5,}")
        self.assertRegex(out, r"INV-\d{4}-\d{6,}")

        # Negative
        self.assert_role_denied("billing_manager", "SELECT * FROM equipment_inspection;")
        self.assert_role_denied(
            "billing_manager",
            "INSERT INTO service_order (turnaround_id, service_type_id, dispatcher_id, planned_start, planned_end) "
            "VALUES (9001, 9001, 9001, '2026-05-01 08:40+00', '2026-05-01 08:55+00');",
        )
        self.assert_role_denied(
            "billing_manager",
            "UPDATE service_order SET status = 'Cancelled' WHERE id = 9002;",
        )
        self.assert_role_denied(
            "billing_manager",
            "INSERT INTO flight_turnaround (aircraft_id, stand_id, arrival_flight_number, departure_flight_number, scheduled_arrival, scheduled_departure) "
            "VALUES (9001, 9002, 'PS401', 'PS402', '2026-05-05 10:00+00', '2026-05-05 11:00+00');",
        )
        self.assert_role_denied(
            "billing_manager",
            "UPDATE flight_turnaround SET status = 'Arrived' WHERE id = 9001;",
        )
        self.assert_role_denied("billing_manager", "DELETE FROM invoice WHERE id = 9001;")
        self.assert_role_denied(
            "billing_manager",
            "UPDATE invoice SET total_amount = 999999 WHERE id = 9001;",
        )
        self.assert_role_denied(
            "billing_manager",
            "INSERT INTO invoice (contract_id, issued_by_id, issue_date, due_date, total_amount) "
            "VALUES (9001, 9003, '2026-05-05', '2026-06-04', 500.00);",
        )

    def test_5_3_4_functional_analytics_viewer(self) -> None:
        # Positive
        self.assert_role_ok(
            "analytics_viewer",
            "SELECT count(*) FROM flight_turnaround;\n"
            "SELECT count(*) FROM service_order;\n"
            "SELECT count(*) FROM invoice;\n"
            "SELECT count(*) FROM delay_incident;\n"
            "SELECT count(*) FROM equipment_inspection;",
        )
        # Negative
        self.assert_role_denied("analytics_viewer", "SELECT * FROM role;")
        self.assert_role_denied("analytics_viewer", "SELECT * FROM employee;")
        self.assert_role_denied("analytics_viewer", "SELECT * FROM employee_role;")
        self.assert_role_denied(
            "analytics_viewer",
            "INSERT INTO airline (iata_code, icao_code, name, country) VALUES ('LH', 'DLH', 'Lufthansa', 'Germany');",
        )
        self.assert_role_denied(
            "analytics_viewer",
            "UPDATE invoice SET status = 'Paid' WHERE id = 9001;",
        )
        self.assert_role_denied("analytics_viewer", "DELETE FROM delay_incident WHERE id = 9001;")
        self.assert_role_denied("analytics_viewer", "SELECT nextval('seq_invoice_number');")


if __name__ == "__main__":
    unittest.main(verbosity=2)
