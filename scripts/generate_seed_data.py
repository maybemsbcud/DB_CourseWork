#!/usr/bin/env python3
"""
Детермінований генератор узгодженого датасету (seed = 2026) для БД наземного обслуговування ПС.
Генерує 24 CSV-файли у data/generated/ та вибірку data/sample_import_data.csv (50 рядків).
Гарантує суворе дотримання всіх бізнес-правил БП-1–БП-18 та відсутність конфліктів EXCLUDE.
"""

from __future__ import annotations

import csv
import heapq
import os
import random
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SEED = 2026

PERMIT_RANK = {
    "L1_RAMP": 1,
    "L2_GSE": 2,
    "L3_TOW": 3,
    "L4_FUEL_DEICE": 4,
}

WINGSPAN_RANK = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6}


def fmt_ts(dt: datetime | None) -> str:
    """Форматує UTC-таймстамп у ISO-рядок для PostgreSQL TIMESTAMPTZ."""
    if dt is None:
        return ""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00")


def fmt_date(d: date | None) -> str:
    """Форматує дату у YYYY-MM-DD."""
    if d is None:
        return ""
    return d.isoformat()


def write_csv(path: Path, headers: list[str], rows: list[list[object]]) -> None:
    """Записує CSV-файл у UTF-8 з порожнім рядком для NULL."""
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)


def main() -> None:
    t0 = time.perf_counter()
    rng = random.Random(SEED)

    root_dir = Path(__file__).resolve().parent.parent
    out_dir = root_dir / "data" / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------------------
    # 1. airline (12 рядків) — БП-1
    # -------------------------------------------------------------------------
    airlines_spec = [
        ("PS", "AUI", "Ukraine International Airlines", "Ukraine", "ops@flyuia.com"),
        ("LH", "DLH", "Lufthansa", "Germany", "ground.ops@dlh.de"),
        ("LO", "LOT", "LOT Polish Airlines", "Poland", "station.kpb@lot.pl"),
        ("TK", "THY", "Turkish Airlines", "Turkey", "handling@thy.com"),
        ("FR", "RYR", "Ryanair", "Ireland", "ops.control@ryanair.com"),
        ("W6", "WZZ", "Wizz Air", "Hungary", "dispatch@wizzair.com"),
        ("AF", "AFR", "Air France", "France", "station@airfrance.fr"),
        ("KL", "KLM", "KLM Royal Dutch Airlines", "Netherlands", "ground@klm.com"),
        ("OS", "AUA", "Austrian Airlines", "Austria", "ops@austrian.com"),
        ("QR", "QTR", "Qatar Airways", "Qatar", "ground.services@qatarairways.com.qa"),
        ("EK", "UAE", "Emirates", "UAE", "dxb.handling@emirates.com"),
        ("CV", "CLX", "Cargolux Airlines", "Luxembourg", "cargo.ops@cargolux.com"),
    ]
    airline_rows = [
        [idx, iata, icao, name, country, contact]
        for idx, (iata, icao, name, country, contact) in enumerate(airlines_spec, start=1)
    ]
    write_csv(
        out_dir / "01_airline.csv",
        ["id", "iata_code", "icao_code", "name", "country", "contact_info"],
        airline_rows,
    )

    # -------------------------------------------------------------------------
    # 2. aircraft_type (10 рядків) — БП-3, БП-5
    # -------------------------------------------------------------------------
    ac_types_spec = [
        ("C208", "Cessna 208B Grand Caravan", "A", "3.97", 14, 20),
        ("CRJ9", "Bombardier CRJ-900", "B", "38.33", 90, 25),
        ("AT76", "ATR 72-600", "C", "23.00", 72, 30),
        ("E195", "Embraer E195-E2", "C", "61.50", 132, 35),
        ("B738", "Boeing 737-800", "C", "79.01", 189, 40),
        ("A320", "Airbus A320neo", "C", "79.00", 186, 40),
        ("B763", "Boeing 767-300ER", "D", "186.88", 269, 55),
        ("B77W", "Boeing 777-300ER", "E", "351.53", 396, 75),
        ("A359", "Airbus A350-900", "E", "280.00", 325, 75),
        ("B748", "Boeing 747-8F", "F", "447.70", 0, 90),
    ]
    ac_type_rows = [
        [idx, icao, model, wcat, mtow, pax, mturn]
        for idx, (icao, model, wcat, mtow, pax, mturn) in enumerate(ac_types_spec, start=1)
    ]
    write_csv(
        out_dir / "02_aircraft_type.csv",
        ["id", "icao_code", "model_name", "wingspan_category", "mtow_tons", "max_passengers", "min_turnaround_min"],
        ac_type_rows,
    )
    ac_type_info = {
        idx: {"icao": icao, "wingspan": wcat, "min_turnaround": mturn, "pax": pax}
        for idx, (icao, _, wcat, _, pax, mturn) in enumerate(ac_types_spec, start=1)
    }

    # -------------------------------------------------------------------------
    # 3. terminal (3 рядки)
    # -------------------------------------------------------------------------
    terminals_spec = [
        ("T1", "Terminal 1 (Domestic & Schengen)", "Головний пасажирський термінал контактних і віддалених стоянок"),
        ("T2", "Terminal 2 (International)", "Міжнародний широкофюзеляжний термінал"),
        ("CARGO", "Cargo Terminal", "Вантажний перон і термінал обробки ULD"),
    ]
    terminal_rows = [[idx, code, name, desc] for idx, (code, name, desc) in enumerate(terminals_spec, start=1)]
    write_csv(out_dir / "03_terminal.csv", ["id", "code", "name", "description"], terminal_rows)

    # -------------------------------------------------------------------------
    # 4. stand_type (4 рядки)
    # -------------------------------------------------------------------------
    stand_types_spec = [
        "Contact (Jetbridge)",
        "Remote",
        "Cargo",
        "De-icing Pad",
    ]
    stand_type_rows = [[idx, name] for idx, name in enumerate(stand_types_spec, start=1)]
    write_csv(out_dir / "04_stand_type.csv", ["id", "name"], stand_type_rows)

    # -------------------------------------------------------------------------
    # 5. role (6 рядків) — БП-7
    # -------------------------------------------------------------------------
    roles_spec = [
        ("Dispatcher", "Диспетчер наземного обслуговування (формування нарядів)"),
        ("RampAgent", "Перонний агент обслуговування ПС та багажу"),
        ("EquipmentOperator", "Оператор наземної спецтехніки GSE"),
        ("GSEInspector", "Інженер-інспектор технічного нагляду GSE"),
        ("BillingManager", "Менеджер білінгу та договірної роботи"),
        ("RampSupervisor", "Бригадир (супервайзер) перонної зміни"),
    ]
    role_rows = [[idx, name, desc] for idx, (name, desc) in enumerate(roles_spec, start=1)]
    write_csv(out_dir / "05_role.csv", ["id", "name", "description"], role_rows)
    role_id_by_name = {name: idx for idx, (name, _) in enumerate(roles_spec, start=1)}

    # -------------------------------------------------------------------------
    # 6. employee (80 рядків) & 13. employee_role (~142 рядки) — БП-7, БП-8
    # -------------------------------------------------------------------------
    first_names = [
        "Олександр", "Андрій", "Дмитро", "Сергій", "Максим", "Іван", "Артем", "Володимир",
        "Юрій", "Віталій", "Олег", "Тарас", "Богдан", "Микола", "Роман", "Денис",
        "Ірина", "Олена", "Наталія", "Тетяна", "Марія", "Анна", "Юлія", "Катерина",
        "Вікторія", "Світлана", "Оксана", "Людмила", "Василь", "Павло",
    ]
    last_names = [
        "Коваленко", "Бондаренко", "Ткаченко", "Шевченко", "Кравченко", "Мельник",
        "Олійник", "Поліщук", "Савченко", "Руденко", "Мороз", "Лисенко", "Петренко",
        "Гриценко", "Сидоренко", "Марченко", "Левченко", "Павленко", "Іваненко", "Кузьменко",
    ]

    employee_rows: list[list[object]] = []
    employee_role_rows: list[list[int]] = []

    dispatcher_ids: list[int] = []
    inspector_ids: list[int] = []
    billing_manager_ids: list[int] = []
    supervisor_ids: list[int] = []
    # (emp_id, permit_rank) для активних операційних працівників
    operational_staff: list[tuple[int, int]] = []

    # Групи: 8 Dispatcher, 6 GSEInspector, 4 BillingManager, 8 RampSupervisor,
    # 50 Active RampAgent/EquipmentOperator, 4 неактивних оператори (OnLeave/Suspended/Dismissed)
    for emp_id in range(1, 81):
        pnum = f"EMP-{emp_id:04d}"
        full_name = f"{last_names[(emp_id * 7) % len(last_names)]} {first_names[(emp_id * 11) % len(first_names)]}"
        phone = f"+38067{1000000 + emp_id * 137:07d}"

        if emp_id <= 8:
            # Dispatcher (без перонного допуску або з NULL — не залучається в бригаду)
            pos = "Ground Handling Dispatcher"
            permit_num, permit_cat, permit_until = None, None, None
            status = "Active"
            dispatcher_ids.append(emp_id)
            employee_role_rows.append([emp_id, role_id_by_name["Dispatcher"]])
        elif emp_id <= 14:
            # GSEInspector
            pos = "GSE Technical Inspector"
            permit_num = f"RP-2026-{emp_id:04d}"
            permit_cat = "L2_GSE"
            permit_until = date(2027, 12, 31)
            status = "Active"
            inspector_ids.append(emp_id)
            employee_role_rows.append([emp_id, role_id_by_name["GSEInspector"]])
        elif emp_id <= 18:
            # BillingManager — строго NULL допуски (БП-8)
            pos = "Aviation Billing Manager"
            permit_num, permit_cat, permit_until = None, None, None
            status = "Active"
            billing_manager_ids.append(emp_id)
            employee_role_rows.append([emp_id, role_id_by_name["BillingManager"]])
        elif emp_id <= 26:
            # RampSupervisor (мають L3_TOW або L4_FUEL_DEICE + 2 ролі)
            pos = "Ramp Shift Supervisor"
            permit_num = f"RP-2026-{emp_id:04d}"
            permit_cat = "L4_FUEL_DEICE" if emp_id % 2 == 0 else "L3_TOW"
            permit_until = date(2027, 12, 31)
            status = "Active"
            supervisor_ids.append(emp_id)
            operational_staff.append((emp_id, PERMIT_RANK[permit_cat]))
            employee_role_rows.append([emp_id, role_id_by_name["RampSupervisor"]])
            employee_role_rows.append([emp_id, role_id_by_name["RampAgent"]])
        elif emp_id <= 76:
            # 50 активних перонних агентів та операторів спецтехніки
            offset = emp_id - 27  # 0..49
            if offset < 12:
                permit_cat = "L1_RAMP"
                pos = "Senior Ramp Agent"
            elif offset < 25:
                permit_cat = "L2_GSE"
                pos = "GSE Equipment Operator"
            elif offset < 37:
                permit_cat = "L3_TOW"
                pos = "Pushback & Loader Operator"
            else:
                permit_cat = "L4_FUEL_DEICE"
                pos = "Fueling & De-icing Specialist"

            permit_num = f"RP-2026-{emp_id:04d}"
            # Для 4 працівників термін закінчується 2026-12-28..2027-01-05 (після горизонту робіт 2026-12-20,
            # але потрапляє у вікно попереджень fn_get_expiring_permits_and_inspections)
            if emp_id in (28, 40, 52, 65):
                permit_until = date(2027, 1, 2)
            else:
                permit_until = date(2027, 12, 31)
            status = "Active"
            operational_staff.append((emp_id, PERMIT_RANK[permit_cat]))
            employee_role_rows.append([emp_id, role_id_by_name["RampAgent"]])
            employee_role_rows.append([emp_id, role_id_by_name["EquipmentOperator"]])
        else:
            # 4 неактивних працівники (без призначень у crew_assignment)
            non_active_statuses = ["OnLeave", "OnLeave", "Suspended", "Dismissed"]
            status = non_active_statuses[emp_id - 77]
            pos = "Ramp Agent"
            permit_num = f"RP-2025-{emp_id:04d}"
            permit_cat = "L2_GSE"
            permit_until = date(2026, 6, 30) if status == "Dismissed" else date(2027, 6, 30)
            employee_role_rows.append([emp_id, role_id_by_name["RampAgent"]])
            employee_role_rows.append([emp_id, role_id_by_name["EquipmentOperator"]])

        employee_rows.append([
            emp_id,
            pnum,
            full_name,
            pos,
            permit_num or "",
            permit_cat or "",
            fmt_date(permit_until),
            phone,
            status,
        ])

    write_csv(
        out_dir / "06_employee.csv",
        [
            "id", "personnel_number", "full_name", "position",
            "ramp_permit_number", "permit_category", "permit_valid_until", "phone", "status",
        ],
        employee_rows,
    )
    write_csv(out_dir / "13_employee_role.csv", ["employee_id", "role_id"], employee_role_rows)

    # -------------------------------------------------------------------------
    # 7. equipment_type (8 рядків, по 2 на кожну категорію L1..L4) — БП-8
    # -------------------------------------------------------------------------
    equip_types_spec = [
        ("Baggage Tractor", "L1_RAMP"),
        ("Belt Loader", "L1_RAMP"),
        ("Passenger Stairs", "L2_GSE"),
        ("Ground Power Unit (GPU)", "L2_GSE"),
        ("Aircraft Pushback Tractor", "L3_TOW"),
        ("Main Deck Cargo Loader", "L3_TOW"),
        ("Fuel Hydrant Dispenser / Bowse", "L4_FUEL_DEICE"),
        ("De-icing / Anti-icing Truck", "L4_FUEL_DEICE"),
    ]
    equip_type_rows = [[idx, name, cat] for idx, (name, cat) in enumerate(equip_types_spec, start=1)]
    write_csv(
        out_dir / "07_equipment_type.csv",
        ["id", "name", "required_permit_category"],
        equip_type_rows,
    )
    equip_type_rank = {idx: PERMIT_RANK[cat] for idx, (_, cat) in enumerate(equip_types_spec, start=1)}

    # -------------------------------------------------------------------------
    # 8. service_category (6 рядків)
    # -------------------------------------------------------------------------
    service_cats_spec = [
        "Ramp Handling",
        "Fueling",
        "Technical & Power",
        "Passenger & Baggage",
        "Cabin & Catering",
        "De-icing & Winter",
    ]
    service_cat_rows = [[idx, name] for idx, name in enumerate(service_cats_spec, start=1)]
    write_csv(out_dir / "08_service_category.csv", ["id", "name"], service_cat_rows)

    # -------------------------------------------------------------------------
    # 9. delay_code (24 рядки, реальні коди IATA) — БП-14
    # -------------------------------------------------------------------------
    delay_codes_spec = [
        ("11", "Late check-in / acceptance after deadline", "Airline"),
        ("14", "Oversales / passenger booking discrepancy", "Airline"),
        ("15", "Boarding discrepancy / missing passenger", "Airline"),
        ("18", "Passenger baggage processing delay", "GroundHandler"),
        ("21", "Cargo documentation error", "Airline"),
        ("22", "Late cargo positioning to aircraft", "GroundHandler"),
        ("31", "Aircraft documentation / loadsheet late", "GroundHandler"),
        ("32", "Loading / unloading delay", "GroundHandler"),
        ("33", "Loading equipment lack or breakdown", "GroundHandler"),
        ("34", "Servicing equipment lack or breakdown", "GroundHandler"),
        ("35", "Aircraft cabin cleaning delay", "GroundHandler"),
        ("36", "Fueling / defueling delay", "GroundHandler"),
        ("37", "Catering late delivery or loading", "ThirdParty"),
        ("38", "ULD / pallet availability delay", "GroundHandler"),
        ("39", "Technical ground power / pushback delay", "GroundHandler"),
        ("41", "Aircraft technical defect", "Airline"),
        ("51", "Damage during ground operations", "GroundHandler"),
        ("71", "Departure airport weather below minima", "Weather"),
        ("75", "De-icing / anti-icing of aircraft", "Weather"),
        ("81", "ATFM due to ATC en-route demand", "ATC"),
        ("85", "Mandatory airport security check", "AirportAuthority"),
        ("87", "Airport stand / taxiway congestion", "AirportAuthority"),
        ("89", "Airport facility / restriction", "AirportAuthority"),
        ("93", "Aircraft rotation / late arrival from previous sector", "Airline"),
    ]
    delay_code_rows = [
        [idx, code, name, party]
        for idx, (code, name, party) in enumerate(delay_codes_spec, start=1)
    ]
    write_csv(
        out_dir / "09_delay_code.csv",
        ["id", "iata_code", "name", "default_responsible_party"],
        delay_code_rows,
    )

    # -------------------------------------------------------------------------
    # 10. handling_contract (24 рядки: по 2 на кожну з 12 авіакомпаній) — БП-2
    # -------------------------------------------------------------------------
    contract_rows: list[list[object]] = []
    # Мапа (airline_id, is_2026_plus) -> (contract_id, valid_from, valid_to, payment_terms_days, status)
    contract_lookup: dict[tuple[int, bool], tuple[int, date, date, int, str]] = {}
    cid = 1
    for al_id in range(1, 13):
        terms = [15, 30, 45][al_id % 3]
        c_num_24 = f"SGHA-2024-{1000 + cid:05d}"
        v_from_24, v_to_24 = date(2024, 1, 1), date(2025, 12, 31)
        contract_rows.append([cid, al_id, c_num_24, fmt_date(v_from_24), fmt_date(v_to_24), terms, "Expired"])
        contract_lookup[(al_id, False)] = (cid, v_from_24, v_to_24, terms, "Expired")
        cid += 1

    for al_id in range(1, 13):
        terms = [15, 30, 45][al_id % 3]
        c_num_26 = f"SGHA-2026-{1000 + cid:05d}"
        v_from_26, v_to_26 = date(2026, 1, 1), date(2027, 12, 31)
        contract_rows.append([cid, al_id, c_num_26, fmt_date(v_from_26), fmt_date(v_to_26), terms, "Active"])
        contract_lookup[(al_id, True)] = (cid, v_from_26, v_to_26, terms, "Active")
        cid += 1

    write_csv(
        out_dir / "10_handling_contract.csv",
        ["id", "airline_id", "contract_number", "valid_from", "valid_to", "payment_terms_days", "status"],
        contract_rows,
    )

    # -------------------------------------------------------------------------
    # 11. aircraft (50 бортів, усі 12 авіакомпаній, усі 10 типів ПС) — БП-1
    # -------------------------------------------------------------------------
    reg_prefixes = {
        1: "UR", 2: "DA", 3: "SP", 4: "TC", 5: "EI", 6: "HA",
        7: "FG", 8: "PH", 9: "OE", 10: "A7", 11: "A6", 12: "LX",
    }
    # Детермінований розподіл: 50 бортів, покриває 12 авіакомпаній та 10 типів ПС
    aircraft_rows: list[list[object]] = []
    active_aircraft: list[tuple[int, int, int]] = []  # (aircraft_id, airline_id, aircraft_type_id)
    for ac_id in range(1, 51):
        al_id = ((ac_id - 1) % 12) + 1
        # Cargolux (12) літає переважно на B748 / B77W / B763
        if al_id == 12:
            ac_type_id = [10, 8, 7][(ac_id // 12) % 3]
        else:
            ac_type_id = ((ac_id - 1) % 10) + 1
        pref = reg_prefixes[al_id]
        suffix = f"{chr(65 + (ac_id * 3) % 26)}{chr(65 + (ac_id * 7) % 26)}{chr(65 + (ac_id * 11) % 26)}"
        reg = f"{pref}-{suffix}"
        mfg_year = 2008 + (ac_id % 17)
        if ac_id == 48:
            status = "Maintenance"
        elif ac_id == 49:
            status = "Stored"
        elif ac_id == 50:
            status = "Decommissioned"
        else:
            status = "Active"
            active_aircraft.append((ac_id, al_id, ac_type_id))
        aircraft_rows.append([ac_id, al_id, ac_type_id, reg, mfg_year, status])

    write_csv(
        out_dir / "11_aircraft.csv",
        ["id", "airline_id", "aircraft_type_id", "registration_number", "manufacture_year", "status"],
        aircraft_rows,
    )

    # -------------------------------------------------------------------------
    # 12. stand (30 стоянок: 28 Available B..F, 1 Maintenance, 1 Closed) — БП-3
    # -------------------------------------------------------------------------
    stands_spec = [
        # (terminal_id, stand_type_id, stand_number, max_wcat, power, hydrant, status)
        (1, 1, "101", "C", True, True, "Available"),
        (1, 1, "102", "C", True, True, "Available"),
        (1, 1, "103", "C", True, True, "Available"),
        (1, 1, "104", "C", True, True, "Available"),
        (1, 1, "105", "D", True, True, "Available"),
        (1, 1, "106", "D", True, True, "Available"),
        (1, 2, "107R", "B", False, False, "Available"),
        (1, 2, "108R", "B", False, False, "Available"),
        (1, 2, "109R", "C", True, False, "Available"),
        (1, 2, "110R", "C", True, False, "Available"),
        (2, 1, "201", "E", True, True, "Available"),
        (2, 1, "202", "E", True, True, "Available"),
        (2, 1, "203", "E", True, True, "Available"),
        (2, 1, "204", "F", True, True, "Available"),
        (2, 1, "205", "D", True, True, "Available"),
        (2, 1, "206", "D", True, True, "Available"),
        (2, 1, "207", "C", True, True, "Available"),
        (2, 1, "208", "C", True, True, "Available"),
        (2, 2, "209R", "E", False, False, "Available"),
        (2, 2, "210R", "D", True, False, "Available"),
        (2, 2, "211R", "B", False, False, "Available"),
        (2, 2, "212R", "B", False, False, "Available"),
        (3, 3, "C01", "F", True, True, "Available"),
        (3, 3, "C02", "F", True, True, "Available"),
        (3, 3, "C03", "E", True, True, "Available"),
        (3, 3, "C04", "D", False, False, "Available"),
        (1, 4, "DEI-1", "C", False, False, "Available"),
        (2, 4, "DEI-2", "E", False, False, "Available"),
        (1, 1, "111M", "C", True, True, "Maintenance"),
        (2, 2, "213X", "D", False, False, "Closed"),
    ]
    stand_rows = [
        [idx, tid, stid, snum, wcat, str(pwr).lower(), str(hyd).lower(), st]
        for idx, (tid, stid, snum, wcat, pwr, hyd, st) in enumerate(stands_spec, start=1)
    ]
    write_csv(
        out_dir / "12_stand.csv",
        [
            "id", "terminal_id", "stand_type_id", "stand_number",
            "max_wingspan_category", "has_fixed_power", "has_fuel_hydrant", "status",
        ],
        stand_rows,
    )
    available_stands = [
        (idx, WINGSPAN_RANK[wcat])
        for idx, (_, _, _, wcat, _, _, st) in enumerate(stands_spec, start=1)
        if st == "Available"
    ]

    # -------------------------------------------------------------------------
    # 14. equipment (60 одиниць: 54 Serviceable + 6 несправних/списаних) — БП-10
    # -------------------------------------------------------------------------
    equip_rows: list[list[object]] = []
    # equip_id -> equipment_type_id (лише для 54 Serviceable)
    serviceable_by_type: dict[int, list[int]] = {et_id: [] for et_id in range(1, 9)}
    broken_ids: list[tuple[int, str]] = []

    models_by_type = {
        1: "TLD JET-16",
        2: "TLD NBL-180",
        3: "TLD ABS-580",
        4: "Houchin 690 GPU",
        5: "Goldhofer AST-1X",
        6: "TLD TXL-838",
        7: "Titan Aviation Hydrant",
        8: "Vestergaard Elephant Beta",
    }

    for eq_id in range(1, 61):
        if eq_id <= 54:
            et_id = ((eq_id - 1) % 8) + 1
            status = "Serviceable"
            serviceable_by_type[et_id].append(eq_id)
        elif eq_id <= 57:
            et_id = ((eq_id - 1) % 8) + 1
            status = "UnderRepair"
            broken_ids.append((eq_id, status))
        elif eq_id <= 59:
            et_id = ((eq_id - 1) % 8) + 1
            status = "InspectionExpired"
            broken_ids.append((eq_id, status))
        else:
            et_id = 5
            status = "Retired"
            broken_ids.append((eq_id, status))

        inv_num = f"GSE-{et_id:02d}-{eq_id:03d}"
        mfg_year = 2014 + (eq_id % 11)
        equip_rows.append([eq_id, et_id, inv_num, models_by_type[et_id], mfg_year, status])

    write_csv(
        out_dir / "14_equipment.csv",
        ["id", "equipment_type_id", "inventory_number", "model", "manufacture_year", "status"],
        equip_rows,
    )

    # -------------------------------------------------------------------------
    # 18. equipment_inspection (~173 рядки) — БП-7, БП-10, БП-12
    # -------------------------------------------------------------------------
    insp_rows: list[list[object]] = []
    insp_id = 1
    for eq_idx in range(1, 55):
        inspector = inspector_ids[(eq_idx - 1) % len(inspector_ids)]
        # 2024 та 2025 роки — повне покриття
        insp_rows.append([
            insp_id, eq_idx, inspector, "2024-01-01", "2024-12-31", "Passed", "Щорічна планова повірка 2024",
        ])
        insp_id += 1
        insp_rows.append([
            insp_id, eq_idx, inspector, "2025-01-01", "2025-12-31", "Passed", "Щорічна планова повірка 2025",
        ])
        insp_id += 1
        # 2026 рік: для 4 одиниць термін добігає 2027-01-05 (вікно попереджень), іншим — 2027-12-31
        v_until = "2027-01-05" if eq_idx in (5, 17, 29, 41) else "2027-12-31"
        insp_rows.append([
            insp_id, eq_idx, inspector, "2026-01-01", v_until, "Passed", "Щорічна планова повірка 2026",
        ])
        insp_id += 1

    for eq_idx, eq_status in broken_ids:
        inspector = inspector_ids[eq_idx % len(inspector_ids)]
        if eq_status == "UnderRepair":
            insp_rows.append([insp_id, eq_idx, inspector, "2025-01-15", "2026-01-14", "Passed", "Плановий огляд 2025"])
            insp_id += 1
            insp_rows.append([insp_id, eq_idx, inspector, "2026-03-10", "2026-09-10", "Failed", "Виявлено несправність гідросистеми"])
            insp_id += 1
        elif eq_status == "InspectionExpired":
            insp_rows.append([insp_id, eq_idx, inspector, "2024-02-01", "2025-01-31", "Passed", "Попередній огляд"])
            insp_id += 1
            insp_rows.append([insp_id, eq_idx, inspector, "2025-02-01", "2026-06-30", "Passed", "Термін дії минув у червні 2026"])
            insp_id += 1
        else:
            insp_rows.append([insp_id, eq_idx, inspector, "2024-01-10", "2024-12-31", "Conditional", "Списано за віком ресурсу"])
            insp_id += 1

    write_csv(
        out_dir / "18_equipment_inspection.csv",
        ["id", "equipment_id", "inspector_id", "inspection_date", "valid_until", "result", "notes"],
        insp_rows,
    )

    # -------------------------------------------------------------------------
    # 15. service_type (20 рядків) & 16. service_tariff (360 рядків) — БП-13
    # -------------------------------------------------------------------------
    # (cat_id, code, name, unit, std_dur_min, base_price_A, equip_types, crew_count)
    service_types_spec = [
        (1, "MARSH-01", "Aircraft Marshalling & Chocks", "service", 15, 65.0, [], 1),
        (1, "PUSH-01", "Aircraft Pushback & Towing", "service", 15, 145.0, [5], 2),
        (1, "TOW-LONG", "Remote Stand Towing", "minute", 25, 8.5, [5], 2),
        (2, "FUEL-JET", "Jet A-1 Refueling Service", "ton", 30, 42.0, [7], 2),
        (2, "DEFUEL-01", "Fuel Defueling Operation", "ton", 40, 68.0, [7], 2),
        (3, "GPU-PWR", "Ground Power Unit 400Hz", "hour", 45, 95.0, [4], 1),
        (3, "ASU-START", "Air Start Unit Engine Support", "service", 20, 180.0, [4], 1),
        (3, "TECH-TRN", "Transit Line Technical Check", "service", 25, 160.0, [], 1),
        (4, "STAIR-PAX", "Passenger Boarding Stairs", "hour", 40, 85.0, [3], 1),
        (4, "BAG-LOAD", "Baggage Loading & Unloading", "kg", 30, 0.08, [1, 2], 2),
        (4, "CARGO-ULD", "Cargo ULD Pallet Handling", "ton", 35, 55.0, [6, 1], 2),
        (4, "PAX-BUS", "Passenger Apron Transfer", "passenger", 20, 3.2, [3], 1),
        (4, "PRM-ASST", "PRM Passenger Assistance", "passenger", 20, 22.0, [], 1),
        (5, "CABIN-CLN", "Aircraft Cabin Turnaround Cleaning", "service", 25, 110.0, [3], 2),
        (5, "WATER-SRV", "Potable Water Servicing", "liter", 15, 0.45, [1], 1),
        (5, "LAV-SRV", "Lavatory Servicing", "service", 15, 90.0, [1], 1),
        (5, "CATER-ULD", "Inflight Catering Uplift", "unit", 25, 38.0, [6], 2),
        (6, "DEICE-T1", "De-icing Fluid Type I Application", "liter", 20, 3.8, [8], 2),
        (6, "ANTIICE-4", "Anti-icing Fluid Type IV Protection", "liter", 20, 4.9, [8], 2),
        (6, "ENG-WARM", "Winter Engine Pre-heating", "minute", 30, 7.2, [4], 1),
    ]
    service_type_rows = [
        [idx, cat_id, code, name, unit, dur]
        for idx, (cat_id, code, name, unit, dur, _, _, _) in enumerate(service_types_spec, start=1)
    ]
    write_csv(
        out_dir / "15_service_type.csv",
        ["id", "service_category_id", "code", "name", "measurement_unit", "standard_duration_min"],
        service_type_rows,
    )

    wingspan_mult = {"A": 0.75, "B": 0.90, "C": 1.00, "D": 1.25, "E": 1.55, "F": 1.90}
    tariff_versions = [
        ("2024-01-01", "2024-12-31", 1.00),
        ("2025-01-01", "2025-12-31", 1.06),
        ("2026-01-01", "", 1.12),
    ]
    tariff_rows: list[list[object]] = []
    # (service_type_id, wingspan_category, year_idx 0/1/2) -> (tariff_id, Decimal unit_price)
    tariff_lookup: dict[tuple[int, str, int], tuple[int, Decimal]] = {}
    tar_id = 1
    for st_id, (_, _, _, _, _, base_p, _, _) in enumerate(service_types_spec, start=1):
        for wcat in ("A", "B", "C", "D", "E", "F"):
            for y_idx, (vf, vt, y_mult) in enumerate(tariff_versions):
                price = Decimal(str(round(base_p * wingspan_mult[wcat] * y_mult, 2))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                if price <= Decimal("0.00"):
                    price = Decimal("0.05")
                tariff_rows.append([tar_id, st_id, wcat, f"{price:.2f}", "USD", vf, vt])
                tariff_lookup[(st_id, wcat, y_idx)] = (tar_id, price)
                tar_id += 1

    write_csv(
        out_dir / "16_service_tariff.csv",
        ["id", "service_type_id", "wingspan_category", "unit_price", "currency", "valid_from", "valid_to"],
        tariff_rows,
    )

    # -------------------------------------------------------------------------
    # 17. flight_turnaround (6 000 рядків) — БП-3, БП-4, БП-5
    # -------------------------------------------------------------------------
    # Формуємо 6 000 запитів візитів із датами у 3 інтервалах:
    # - 5 100 закритих (Departed/Completed) + 120 Cancelled у 2024-01-01..2026-11-30
    # - 150 закритих (Completed/Departed) у 2026-12-01..2026-12-09 (для грудневого небілінгованого пулу)
    # - 600 активних/найближчих (Planned/Arrived/InProgress) + 30 Cancelled у 2026-12-10..2026-12-20
    t_2024_start = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
    t_2026_nov_end = datetime(2026, 11, 30, 22, 0, tzinfo=timezone.utc)
    t_2026_dec_start = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    t_2026_dec9_end = datetime(2026, 12, 9, 22, 0, tzinfo=timezone.utc)
    t_2026_dec10_start = datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc)
    t_2026_dec20_end = datetime(2026, 12, 20, 18, 0, tzinfo=timezone.utc)

    span_hist = int((t_2026_nov_end - t_2024_start).total_seconds())
    span_dec_early = int((t_2026_dec9_end - t_2026_dec_start).total_seconds())
    span_dec_active = int((t_2026_dec20_end - t_2026_dec10_start).total_seconds())

    turnaround_specs: list[tuple[datetime, str]] = []
    for _ in range(5100):
        dt = t_2024_start + timedelta(seconds=rng.randint(0, span_hist))
        st = "Departed" if rng.random() < 0.85 else "Completed"
        turnaround_specs.append((dt, st))
    for _ in range(120):
        dt = t_2024_start + timedelta(seconds=rng.randint(0, span_hist))
        turnaround_specs.append((dt, "Cancelled"))
    for _ in range(150):
        dt = t_2026_dec_start + timedelta(seconds=rng.randint(0, span_dec_early))
        st = "Completed" if rng.random() < 0.7 else "Departed"
        turnaround_specs.append((dt, st))
    for idx in range(600):
        dt = t_2026_dec10_start + timedelta(seconds=rng.randint(0, span_dec_active))
        if idx < 250:
            st = "Planned"
        elif idx < 400:
            st = "Arrived"
        else:
            st = "InProgress"
        turnaround_specs.append((dt, st))
    for _ in range(30):
        dt = t_2026_dec10_start + timedelta(seconds=rng.randint(0, span_dec_active))
        turnaround_specs.append((dt, "Cancelled"))

    assert len(turnaround_specs) == 6000
    turnaround_specs.sort(key=lambda x: x[0])

    stand_busy_until = {st_id: t_2024_start - timedelta(hours=1) for st_id, _ in available_stands}
    ac_busy_until = {ac_id: t_2024_start - timedelta(hours=1) for ac_id, _, _ in active_aircraft}

    turnaround_rows: list[list[object]] = []
    # Метадані для подальшої генерації нарядів, затримок та рахунків
    turnaround_meta: dict[int, dict[str, object]] = {}

    airline_iata = {idx: spec[0] for idx, spec in enumerate(airlines_spec, start=1)}

    for ft_id, (target_dt, status) in enumerate(turnaround_specs, start=1):
        # Випадковий активний борт (з пріоритетом вільних на target_dt)
        cand_acs = rng.sample(active_aircraft, 6)
        chosen_ac = min(cand_acs, key=lambda x: ac_busy_until[x[0]])
        ac_id, al_id, ac_type_id = chosen_ac
        ac_meta = ac_type_info[ac_type_id]
        wcat = ac_meta["wingspan"]
        w_rank = WINGSPAN_RANK[wcat]
        min_turn = int(ac_meta["min_turnaround"])

        compat_stands = [s_id for s_id, s_rank in available_stands if s_rank >= w_rank]

        if status == "Cancelled":
            stand_id = rng.choice(compat_stands) if rng.random() < 0.5 else None
            sched_arr = target_dt.replace(second=0, microsecond=0)
            dur_min = min_turn + rng.randint(15, 50)
            sched_dep = sched_arr + timedelta(minutes=dur_min)
            act_arr, act_dep = None, None
        else:
            # Підбір стоянки, вільної на момент >= max(target_dt, ac_busy_until)
            base_start = max(target_dt, ac_busy_until[ac_id]).replace(second=0, microsecond=0)
            free_stands = [s_id for s_id in compat_stands if stand_busy_until[s_id] <= base_start]
            if free_stands:
                stand_id = rng.choice(free_stands)
                slot_start = base_start
            else:
                stand_id = min(compat_stands, key=lambda s_id: stand_busy_until[s_id])
                slot_start = max(base_start, stand_busy_until[stand_id]).replace(second=0, microsecond=0)

            dur_min = min_turn + rng.randint(15, 70)
            sched_arr = slot_start
            sched_dep = sched_arr + timedelta(minutes=dur_min)

            if status in ("Completed", "Departed"):
                arr_offset = rng.randint(0, 8)
                act_arr = sched_arr + timedelta(minutes=arr_offset)
                act_dur = max(min_turn, dur_min + rng.randint(-5, 12))
                act_dep = act_arr + timedelta(minutes=act_dur)
                slot_end = max(sched_dep, act_dep)
            elif status in ("Arrived", "InProgress"):
                arr_offset = rng.randint(0, 6)
                act_arr = sched_arr + timedelta(minutes=arr_offset)
                act_dep = None
                slot_end = max(sched_dep, act_arr + timedelta(minutes=10))
            else:  # Planned
                act_arr, act_dep = None, None
                slot_end = sched_dep

            stand_busy_until[stand_id] = slot_end + timedelta(minutes=15)
            ac_busy_until[ac_id] = slot_end + timedelta(minutes=30)

        iata = airline_iata[al_id]
        arr_flt = f"{iata}{100 + (ft_id * 3) % 8900}"
        dep_flt = f"{iata}{101 + (ft_id * 3) % 8900}"
        if al_id == 12:
            flt_cat = "Cargo"
        else:
            r_cat = rng.random()
            if r_cat < 0.80:
                flt_cat = "Scheduled"
            elif r_cat < 0.92:
                flt_cat = "Charter"
            elif r_cat < 0.96:
                flt_cat = "Cargo"
            elif r_cat < 0.985:
                flt_cat = "Technical"
            else:
                flt_cat = "VIP"

        turnaround_rows.append([
            ft_id,
            ac_id,
            stand_id if stand_id is not None else "",
            arr_flt,
            dep_flt,
            fmt_ts(sched_arr),
            fmt_ts(act_arr),
            fmt_ts(sched_dep),
            fmt_ts(act_dep),
            flt_cat,
            status,
        ])
        turnaround_meta[ft_id] = {
            "airline_id": al_id,
            "wingspan": wcat,
            "pax": ac_meta["pax"],
            "sched_arr": sched_arr,
            "sched_dep": sched_dep,
            "act_arr": act_arr,
            "act_dep": act_dep,
            "status": status,
        }

    ft_headers = [
        "id", "aircraft_id", "stand_id", "arrival_flight_number", "departure_flight_number",
        "scheduled_arrival", "actual_arrival", "scheduled_departure", "actual_departure",
        "flight_category", "status",
    ]
    write_csv(out_dir / "17_flight_turnaround.csv", ft_headers, turnaround_rows)

    # Вибірка перших 50 рядків із заголовком для Додатку В
    write_csv(root_dir / "data" / "sample_import_data.csv", ft_headers, turnaround_rows[:50])

    # -------------------------------------------------------------------------
    # 19. service_order (~30 000+ рядків) — БП-6, БП-7, БП-17
    # -------------------------------------------------------------------------
    # Послуги для звичайних рейсів та вантажних рейсів
    pax_service_pool = [1, 2, 4, 6, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19, 20]
    cargo_service_pool = [1, 2, 3, 4, 6, 7, 8, 11, 18, 19, 20]

    order_rows: list[list[object]] = []
    # Записи для подальшого призначення ресурсів, затримок та білінгу
    assignable_orders: list[dict[str, object]] = []
    orders_by_turnaround: dict[int, list[int]] = {}
    completed_orders_meta: list[dict[str, object]] = []

    so_id = 1
    for ft_id in range(1, 6001):
        meta = turnaround_meta[ft_id]
        ft_status = str(meta["status"])
        sched_arr: datetime = meta["sched_arr"]  # type: ignore[assignment]
        sched_dep: datetime = meta["sched_dep"]  # type: ignore[assignment]
        act_arr: datetime | None = meta["act_arr"]  # type: ignore[assignment]
        act_dep: datetime | None = meta["act_dep"]  # type: ignore[assignment]

        orders_by_turnaround[ft_id] = []

        if ft_status == "Cancelled":
            # БП-6: під скасованим візитом допустимі виключно скасовані наряди (без призначень!)
            for st_id in (1, 4):
                disp_id = rng.choice(dispatcher_ids)
                p_start = sched_arr + timedelta(minutes=5)
                p_end = p_start + timedelta(minutes=20)
                order_rows.append([
                    so_id, ft_id, st_id, disp_id,
                    fmt_ts(p_start), fmt_ts(p_end), "", "", "1.00", "Cancelled",
                    "Скасовано разом із рейсом",
                ])
                orders_by_turnaround[ft_id].append(so_id)
                so_id += 1
            continue

        pool = cargo_service_pool if meta["pax"] == 0 else pax_service_pool
        # 5 або 6 унікальних послуг на кожен нескасований візит (~5.2 * 5850 ≈ 30 420)
        n_orders = 6 if rng.random() < 0.22 else 5
        chosen_sts = rng.sample(pool, n_orders)

        win_start = act_arr if act_arr is not None else sched_arr
        win_end = act_dep if act_dep is not None else sched_dep
        win_total_min = max(25, int((win_end - win_start).total_seconds() // 60))

        for idx_o, st_id in enumerate(chosen_sts):
            st_spec = service_types_spec[st_id - 1]
            std_dur = int(st_spec[4])
            unit = str(st_spec[3])
            disp_id = rng.choice(dispatcher_ids)

            offset_min = min(win_total_min - 15, idx_o * max(3, (win_total_min - 15) // n_orders))
            p_start = win_start + timedelta(minutes=offset_min)
            p_dur = max(10, min(std_dur, max(12, win_total_min - offset_min)))
            p_end = p_start + timedelta(minutes=p_dur)

            # Кількість у реалістичних одиницях
            if unit == "service":
                qty = Decimal("1.00")
            elif unit == "hour":
                qty = Decimal(str(round(p_dur / 60.0, 2))).quantize(Decimal("0.01"))
                if qty < Decimal("0.25"):
                    qty = Decimal("0.50")
            elif unit == "minute":
                qty = Decimal(f"{p_dur}.00")
            elif unit == "ton":
                qty = Decimal(str(round(rng.uniform(4.0, 28.0), 2))).quantize(Decimal("0.01"))
            elif unit == "liter":
                qty = Decimal(str(round(rng.uniform(120.0, 650.0), 2))).quantize(Decimal("0.01"))
            elif unit == "kg":
                qty = Decimal(str(round(rng.uniform(800.0, 3200.0), 2))).quantize(Decimal("0.01"))
            elif unit == "passenger":
                max_p = max(20, int(meta["pax"]))
                qty = Decimal(f"{rng.randint(max(10, max_p // 3), max_p)}.00")
            else:  # unit
                qty = Decimal(f"{rng.randint(2, 12)}.00")

            # Визначення статусу наряду залежно від статусу візиту
            if ft_status in ("Departed", "Completed"):
                if rng.random() < 0.088:
                    o_status = "Cancelled"
                    a_start, a_end = None, None
                else:
                    o_status = "Completed"
                    a_start = p_start + timedelta(minutes=rng.randint(0, 3))
                    a_end = a_start + timedelta(minutes=max(10, p_dur + rng.randint(-2, 5)))
            elif ft_status == "InProgress":
                r_st = rng.random()
                if r_st < 0.35:
                    o_status = "Completed"
                    a_start = p_start
                    a_end = p_start + timedelta(minutes=max(10, p_dur))
                elif r_st < 0.70:
                    o_status = "InProgress"
                    a_start = p_start
                    a_end = None
                elif r_st < 0.90:
                    o_status = "Assigned"
                    a_start, a_end = None, None
                else:
                    o_status = "Planned"
                    a_start, a_end = None, None
            elif ft_status == "Arrived":
                r_st = rng.random()
                if r_st < 0.50:
                    o_status = "Assigned"
                    a_start, a_end = None, None
                elif r_st < 0.80:
                    o_status = "InProgress"
                    a_start = p_start
                    a_end = None
                else:
                    o_status = "Planned"
                    a_start, a_end = None, None
            else:  # Planned
                o_status = "Assigned" if rng.random() < 0.55 else "Planned"
                a_start, a_end = None, None

            order_rows.append([
                so_id,
                ft_id,
                st_id,
                disp_id,
                fmt_ts(p_start),
                fmt_ts(p_end),
                fmt_ts(a_start),
                fmt_ts(a_end),
                f"{qty:.2f}",
                o_status,
                "" if o_status != "Cancelled" else "Операційне скасування наряду",
            ])
            orders_by_turnaround[ft_id].append(so_id)

            if o_status in ("Completed", "InProgress", "Assigned"):
                assign_from = a_start if a_start is not None else p_start
                assign_to = a_end if a_end is not None else p_end
                if assign_to <= assign_from:
                    assign_to = assign_from + timedelta(minutes=15)
                assignable_orders.append({
                    "so_id": so_id,
                    "service_type_id": st_id,
                    "assign_from": assign_from,
                    "assign_to": assign_to,
                })

            if o_status == "Completed":
                completed_orders_meta.append({
                    "so_id": so_id,
                    "airline_id": meta["airline_id"],
                    "wingspan": meta["wingspan"],
                    "service_type_id": st_id,
                    "quantity": qty,
                    "completed_at": a_end if a_end is not None else p_end,
                })

            so_id += 1

    write_csv(
        out_dir / "19_service_order.csv",
        [
            "id", "turnaround_id", "service_type_id", "dispatcher_id",
            "planned_start", "planned_end", "actual_start", "actual_end",
            "quantity", "status", "notes",
        ],
        order_rows,
    )

    # -------------------------------------------------------------------------
    # 20. crew_assignment (~38 000) & 21. equipment_assignment (~22 000) — БП-8..11
    # -------------------------------------------------------------------------
    assignable_orders.sort(key=lambda x: (x["assign_from"], x["so_id"]))  # type: ignore[arg-type, return-value]

    equip_heaps: dict[int, list[tuple[datetime, int]]] = {
        et_id: [(t_2024_start - timedelta(days=1), eq_id) for eq_id in eq_ids]
        for et_id, eq_ids in serviceable_by_type.items()
    }
    for h in equip_heaps.values():
        heapq.heapify(h)

    emp_busy_until: dict[int, datetime] = {
        emp_id: t_2024_start - timedelta(days=1) for emp_id, _ in operational_staff
    }
    # Сортуємо персонал за найменшим рангом допуску, щоб берегти L4_FUEL_DEICE для L4-робіт
    operational_staff_sorted = sorted(operational_staff, key=lambda x: (x[1], x[0]))

    crew_rows: list[list[object]] = []
    equip_assign_rows: list[list[object]] = []
    ca_id = 1
    ea_id = 1
    emp_cursor = 0
    n_staff = len(operational_staff_sorted)

    for ord_info in assignable_orders:
        o_id = int(ord_info["so_id"])  # type: ignore[arg-type]
        st_id = int(ord_info["service_type_id"])  # type: ignore[arg-type]
        a_from: datetime = ord_info["assign_from"]  # type: ignore[assignment]
        a_to: datetime = ord_info["assign_to"]  # type: ignore[assignment]

        st_spec = service_types_spec[st_id - 1]
        req_et_ids: list[int] = st_spec[6]  # type: ignore[assignment]
        target_crew = int(st_spec[7])

        # 1. Спочатку призначаємо спецтехніку (перевіряючи вільність через min-heap)
        max_req_rank = 1
        for et_id in req_et_ids:
            h = equip_heaps[et_id]
            earliest_free, eq_id = h[0]
            if earliest_free <= a_from:
                heapq.heapreplace(h, (a_to, eq_id))
                eng_hrs = Decimal(str(round((a_to - a_from).total_seconds() / 3600.0 * 0.85, 2))).quantize(
                    Decimal("0.01")
                )
                equip_assign_rows.append([
                    ea_id, o_id, eq_id, fmt_ts(a_from), fmt_ts(a_to), f"{eng_hrs:.2f}",
                ])
                ea_id += 1
                max_req_rank = max(max_req_rank, equip_type_rank[et_id])

        # 2. Призначаємо бригаду з достатнім рівнем допуску (БП-8) і без перетину часу (БП-9)
        assigned_emps: list[int] = []
        # Починаємо пошук із обертового зміщення, щоб навантаження розподілялося рівномірно
        for step in range(n_staff):
            emp_id, emp_rank = operational_staff_sorted[(emp_cursor + step) % n_staff]
            if emp_rank < max_req_rank:
                continue
            if emp_busy_until[emp_id] <= a_from:
                assigned_emps.append(emp_id)
                emp_busy_until[emp_id] = a_to
                if len(assigned_emps) == target_crew:
                    emp_cursor = (emp_cursor + step + 1) % n_staff
                    break

        for idx_c, emp_id in enumerate(assigned_emps):
            if idx_c == 0:
                c_role = "Operator" if req_et_ids else "Lead"
            else:
                c_role = "Driver" if req_et_ids else "SafetyObserver"
            crew_rows.append([ca_id, o_id, emp_id, c_role, fmt_ts(a_from), fmt_ts(a_to)])
            ca_id += 1

    write_csv(
        out_dir / "20_crew_assignment.csv",
        ["id", "service_order_id", "employee_id", "assignment_role", "started_at", "finished_at"],
        crew_rows,
    )
    write_csv(
        out_dir / "21_equipment_assignment.csv",
        ["id", "service_order_id", "equipment_id", "assigned_from", "assigned_to", "engine_hours_used"],
        equip_assign_rows,
    )

    # -------------------------------------------------------------------------
    # 22. delay_incident (~1 800 рядків) — БП-14, БП-15
    # -------------------------------------------------------------------------
    delay_rows: list[list[object]] = []
    # Вибираємо ~1 800 нескасованих візитів
    non_cancelled_fts = [ft_id for ft_id, m in turnaround_meta.items() if m["status"] != "Cancelled"]
    sampled_delay_fts = rng.sample(non_cancelled_fts, 1800)
    sampled_delay_fts.sort()

    reporters = dispatcher_ids + supervisor_ids
    for di_id, ft_id in enumerate(sampled_delay_fts, start=1):
        meta = turnaround_meta[ft_id]
        dc_id = rng.randint(1, 24)
        def_party = delay_codes_spec[dc_id - 1][2]
        # ~60% інцидентів прив’язані до наряду того ж візиту (БП-15)
        ft_orders = orders_by_turnaround[ft_id]
        so_ref = rng.choice(ft_orders) if (ft_orders and rng.random() < 0.60) else ""
        rep_id = rng.choice(reporters)
        delay_min = rng.randint(5, 75)
        rep_at: datetime = meta["sched_dep"]  # type: ignore[assignment]
        desc = f"Затримка вильоту на {delay_min} хв за кодом IATA {delay_codes_spec[dc_id - 1][0]}"
        delay_rows.append([
            di_id, ft_id, so_ref, dc_id, rep_id, delay_min, def_party, fmt_ts(rep_at), desc,
        ])

    write_csv(
        out_dir / "22_delay_incident.csv",
        [
            "id", "turnaround_id", "service_order_id", "delay_code_id",
            "reported_by_id", "delay_minutes", "responsible_party", "reported_at", "description",
        ],
        delay_rows,
    )

    # -------------------------------------------------------------------------
    # 23. invoice (~350 рахунків) & 24. invoice_line (~22 000 позицій) — БП-16..18
    # -------------------------------------------------------------------------
    # Групуємо Completed наряди до 2026-11-30 включно за (airline_id, YYYY, MM);
    # наряди 2026-12 лишаємо небілінгованими для тестів sp_generate_invoice_for_contract.
    buckets: dict[tuple[int, int, int], list[dict[str, object]]] = {}
    for om in completed_orders_meta:
        comp_dt: datetime = om["completed_at"]  # type: ignore[assignment]
        if comp_dt.year == 2026 and comp_dt.month == 12:
            continue  # ~10% грудневих нарядів без рахунку
        key = (int(om["airline_id"]), comp_dt.year, comp_dt.month)  # type: ignore[arg-type]
        buckets.setdefault(key, []).append(om)

    invoice_rows: list[list[object]] = []
    invoice_line_rows: list[list[object]] = []
    inv_id = 1
    il_id = 1

    # Беремо 340+ місячних бакетів (2024-01..2026-11), лишаючи окремі листопадові/грудневі відкритими
    sorted_keys = sorted(buckets.keys(), key=lambda k: (k[1], k[2], k[0]))
    for al_id, yr, mo in sorted_keys:
        items = buckets[(al_id, yr, mo)]
        # Залишаємо частину нарядів кінця 2026 (2026-10..2026-11 для частини авіакомпаній + весь 2026-12) небілінгованими
        if yr == 2026 and ((mo == 11) or (mo == 10 and al_id > 6)):
            continue
        # Для реалістичного розподілу (~350 рахунків, ~21 500 рядків) пропускаємо рідкісні бакети < 5 позицій
        if yr < 2026 and mo == 1 and al_id > 10:
            continue

        is_2026_plus = yr >= 2026
        c_id, v_from, v_to, pay_terms, _ = contract_lookup[(al_id, is_2026_plus)]

        # Дата виставлення рахунку: останній день місяця (в межах договору)
        if mo == 12:
            issue_dt = date(yr, 12, 31)
        else:
            issue_dt = date(yr, mo + 1, 1) - timedelta(days=1)
        if issue_dt < v_from:
            issue_dt = v_from
        if issue_dt > v_to:
            issue_dt = v_to
        due_dt = issue_dt + timedelta(days=pay_terms)

        # Статус рахунку сумісний із БП-16 (для Expired договорів 2024-2025 — лише Paid/Overdue)
        if not is_2026_plus:
            inv_status = "Paid" if rng.random() < 0.96 else "Overdue"
        else:
            if mo <= 9:
                inv_status = "Paid" if rng.random() < 0.90 else "Overdue"
            elif mo == 10:
                inv_status = "Paid" if rng.random() < 0.60 else "Issued"
            else:
                inv_status = "Issued"

        issued_by = rng.choice(billing_manager_ids)
        inv_num = f"INV-{yr}-{10000 + inv_id:06d}"

        total_amount = Decimal("0.00")
        for om in items:
            comp_dt = om["completed_at"]  # type: ignore[assignment]
            y_idx = 0 if comp_dt.year == 2024 else (1 if comp_dt.year == 2025 else 2)
            t_id, u_price = tariff_lookup[(int(om["service_type_id"]), str(om["wingspan"]), y_idx)]  # type: ignore[arg-type]
            qty: Decimal = om["quantity"]  # type: ignore[assignment]
            line_amt = (qty * u_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_amount += line_amt

            invoice_line_rows.append([
                il_id,
                inv_id,
                om["so_id"],
                t_id,
                f"{qty:.2f}",
                f"{u_price:.2f}",
            ])
            il_id += 1

        invoice_rows.append([
            inv_id,
            c_id,
            issued_by,
            inv_num,
            fmt_date(issue_dt),
            fmt_date(due_dt),
            f"{total_amount:.2f}",
            "USD",
            inv_status,
        ])
        inv_id += 1

    write_csv(
        out_dir / "23_invoice.csv",
        ["id", "contract_id", "issued_by_id", "invoice_number", "issue_date", "due_date", "total_amount", "currency", "status"],
        invoice_rows,
    )
    write_csv(
        out_dir / "24_invoice_line.csv",
        ["id", "invoice_id", "service_order_id", "tariff_id", "quantity", "applied_unit_price"],
        invoice_line_rows,
    )

    elapsed = time.perf_counter() - t0
    counts = [
        ("01_airline", len(airline_rows)),
        ("02_aircraft_type", len(ac_type_rows)),
        ("03_terminal", len(terminal_rows)),
        ("04_stand_type", len(stand_type_rows)),
        ("05_role", len(role_rows)),
        ("06_employee", len(employee_rows)),
        ("07_equipment_type", len(equip_type_rows)),
        ("08_service_category", len(service_cat_rows)),
        ("09_delay_code", len(delay_code_rows)),
        ("10_handling_contract", len(contract_rows)),
        ("11_aircraft", len(aircraft_rows)),
        ("12_stand", len(stand_rows)),
        ("13_employee_role", len(employee_role_rows)),
        ("14_equipment", len(equip_rows)),
        ("15_service_type", len(service_type_rows)),
        ("16_service_tariff", len(tariff_rows)),
        ("17_flight_turnaround", len(turnaround_rows)),
        ("18_equipment_inspection", len(insp_rows)),
        ("19_service_order", len(order_rows)),
        ("20_crew_assignment", len(crew_rows)),
        ("21_equipment_assignment", len(equip_assign_rows)),
        ("22_delay_incident", len(delay_rows)),
        ("23_invoice", len(invoice_rows)),
        ("24_invoice_line", len(invoice_line_rows)),
    ]
    total_rows = sum(c for _, c in counts)
    print(f"Generated 24 CSV files + sample_import_data.csv in {elapsed:.2f}s (total rows: {total_rows:,})")
    for name, cnt in counts:
        print(f"  {name:<26} {cnt:>8,}")


if __name__ == "__main__":
    main()
