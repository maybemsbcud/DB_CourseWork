#!/usr/bin/env python3
"""
Генератор ER-діаграми (24 сутності, 30 зв'язків) у нотації Crow's Foot:
- Оновлено: додано PermitCategory у Employee, чітко розведено ServiceOrder -> InvoiceLine (1:0..1)
  та ServiceOrder -> DelayIncident (0..1:0..N), додано підписи ролей на гілках від Employee,
  збільшено чіткість символів Crow's Foot для ідеальної читабельності на альбомній сторінці А4.
"""

import os
import xml.etree.ElementTree as ET
from xml.dom import minidom

TABLE_W = 248
HEADER_H = 30
ROW_H = 23

COL_X = {
    1: 45,
    2: 435,
    3: 890,
    4: 1365,
}

ENTITIES = [
    # --- Колонка 1: Довідники (7) ---
    ("Airline", 1, [
        ("Id (PK)", True),
        ("IataCode", False),
        ("IcaoCode", False),
        ("Name", False),
        ("Country", False),
        ("ContactInfo", False),
    ]),
    ("AircraftType", 1, [
        ("Id (PK)", True),
        ("IcaoCode", False),
        ("ModelName", False),
        ("WingspanCategory", False),
        ("MtowTons", False),
        ("MaxPassengers", False),
        ("MinTurnaroundMin", False),
    ]),
    ("Terminal", 1, [
        ("Id (PK)", True),
        ("Code", False),
        ("Name", False),
        ("Description", False),
    ]),
    ("StandType", 1, [
        ("Id (PK)", True),
        ("Name", False),
    ]),
    ("ServiceCategory", 1, [
        ("Id (PK)", True),
        ("Name", False),
    ]),
    ("EquipmentType", 1, [
        ("Id (PK)", True),
        ("Name", False),
        ("RequiredPermitCategory", False),
    ]),
    ("Role", 1, [
        ("Id (PK)", True),
        ("Name", False),
        ("Description", False),
    ]),

    # --- Колонка 2: Ресурси, флот, договори, тарифи (8) ---
    ("HandlingContract", 2, [
        ("Id (PK)", True),
        ("AirlineId (FK)", True),
        ("ContractNumber", False),
        ("ValidFrom", False),
        ("ValidTo", False),
        ("PaymentTermsDays", False),
        ("Status", False),
    ]),
    ("Aircraft", 2, [
        ("Id (PK)", True),
        ("AirlineId (FK)", True),
        ("AircraftTypeId (FK)", True),
        ("RegistrationNumber", False),
        ("ManufactureYear", False),
        ("Status", False),
    ]),
    ("Stand", 2, [
        ("Id (PK)", True),
        ("TerminalId (FK)", True),
        ("StandTypeId (FK)", True),
        ("StandNumber", False),
        ("MaxWingspanCategory", False),
        ("HasFixedPower", False),
        ("HasFuelHydrant", False),
        ("Status", False),
    ]),
    ("ServiceType", 2, [
        ("Id (PK)", True),
        ("ServiceCategoryId (FK)", True),
        ("Code", False),
        ("Name", False),
        ("MeasurementUnit", False),
        ("StandardDurationMin", False),
    ]),
    ("ServiceTariff", 2, [
        ("Id (PK)", True),
        ("ServiceTypeId (FK)", True),
        ("WingspanCategory", False),
        ("UnitPrice", False),
        ("Currency", False),
        ("ValidFrom", False),
        ("ValidTo", False),
    ]),
    ("Equipment", 2, [
        ("Id (PK)", True),
        ("EquipmentTypeId (FK)", True),
        ("InventoryNumber", False),
        ("Model", False),
        ("ManufactureYear", False),
        ("Status", False),
    ]),
    ("Employee", 2, [
        ("Id (PK)", True),
        ("PersonnelNumber", False),
        ("FullName", False),
        ("Position", False),
        ("RampPermitNumber", False),
        ("PermitCategory", False),
        ("PermitValidUntil", False),
        ("Phone", False),
        ("Status", False),
    ]),
    ("EmployeeRole", 2, [
        ("EmployeeId (PK, FK)", True),
        ("RoleId (PK, FK)", True),
    ]),

    # --- Колонка 3: Операційне ядро (5) ---
    ("FlightTurnaround", 3, [
        ("Id (PK)", True),
        ("AircraftId (FK)", True),
        ("StandId (FK)", True),
        ("ArrivalFlightNumber", False),
        ("DepartureFlightNumber", False),
        ("ScheduledArrival", False),
        ("ActualArrival", False),
        ("ScheduledDeparture", False),
        ("ActualDeparture", False),
        ("FlightCategory", False),
        ("Status", False),
    ]),
    ("ServiceOrder", 3, [
        ("Id (PK)", True),
        ("TurnaroundId (FK)", True),
        ("ServiceTypeId (FK)", True),
        ("DispatcherId (FK)", True),
        ("PlannedStart", False),
        ("PlannedEnd", False),
        ("ActualStart", False),
        ("ActualEnd", False),
        ("Quantity", False),
        ("Status", False),
        ("Notes", False),
    ]),
    ("EquipmentAssignment", 3, [
        ("Id (PK)", True),
        ("ServiceOrderId (FK)", True),
        ("EquipmentId (FK)", True),
        ("AssignedFrom", False),
        ("AssignedTo", False),
        ("EngineHoursUsed", False),
    ]),
    ("EquipmentInspection", 3, [
        ("Id (PK)", True),
        ("EquipmentId (FK)", True),
        ("InspectorId (FK)", True),
        ("InspectionDate", False),
        ("ValidUntil", False),
        ("Result", False),
        ("Notes", False),
    ]),
    ("CrewAssignment", 3, [
        ("Id (PK)", True),
        ("ServiceOrderId (FK)", True),
        ("EmployeeId (FK)", True),
        ("AssignmentRole", False),
        ("StartedAt", False),
        ("FinishedAt", False),
    ]),

    # --- Колонка 4: Білінг та інциденти (4) ---
    ("Invoice", 4, [
        ("Id (PK)", True),
        ("ContractId (FK)", True),
        ("IssuedById (FK)", True),
        ("InvoiceNumber", False),
        ("IssueDate", False),
        ("DueDate", False),
        ("TotalAmount", False),
        ("Currency", False),
        ("Status", False),
    ]),
    ("InvoiceLine", 4, [
        ("Id (PK)", True),
        ("InvoiceId (FK)", True),
        ("ServiceOrderId (FK)", True),
        ("TariffId (FK)", True),
        ("Quantity", False),
        ("AppliedUnitPrice", False),
        ("LineAmount", False),
    ]),
    ("DelayCode", 4, [
        ("Id (PK)", True),
        ("IataCode", False),
        ("Name", False),
        ("DefaultResponsibleParty", False),
    ]),
    ("DelayIncident", 4, [
        ("Id (PK)", True),
        ("TurnaroundId (FK)", True),
        ("ServiceOrderId (FK)", True),
        ("DelayCodeId (FK)", True),
        ("ReportedById (FK)", True),
        ("DelayMinutes", False),
        ("ResponsibleParty", False),
        ("ReportedAt", False),
        ("Description", False),
    ]),
]

CUSTOM_Y = {
    # Col 1
    "Airline": 40,
    "AircraftType": 240,
    "Terminal": 470,
    "StandType": 625,
    "ServiceCategory": 765,
    "EquipmentType": 1165,
    "Role": 1495,

    # Col 2
    "HandlingContract": 40,
    "Aircraft": 250,
    "Stand": 455,
    "ServiceType": 700,
    "ServiceTariff": 905,
    "Equipment": 1130,
    "Employee": 1330,
    "EmployeeRole": 1605,

    # Col 3
    "FlightTurnaround": 240,
    "ServiceOrder": 565,
    "EquipmentAssignment": 945,
    "EquipmentInspection": 1160,
    "CrewAssignment": 1390,

    # Col 4
    "Invoice": 40,
    "InvoiceLine": 410,
    "DelayCode": 725,
    "DelayIncident": 910,
}

# 30 зв'язків:
# (src_entity, src_attr, dst_entity, dst_attr, start_card, end_card, route_info, label_spec)
# label_spec: None або (text, x, y)
RELATIONS = [
    # Col 1 -> Col 2
    ("Airline", "Id (PK)", "HandlingContract", "AirlineId (FK)", "1", "0..N", ("R", "L", 325), None),
    ("Airline", "Id (PK)", "Aircraft", "AirlineId (FK)", "1", "0..N", ("R", "L", 345), None),
    ("AircraftType", "Id (PK)", "Aircraft", "AircraftTypeId (FK)", "1", "0..N", ("R", "L", 365), None),
    ("Terminal", "Id (PK)", "Stand", "TerminalId (FK)", "1", "1..N", ("R", "L", 345), None),
    ("StandType", "Id (PK)", "Stand", "StandTypeId (FK)", "1", "0..N", ("R", "L", 370), None),
    ("ServiceCategory", "Id (PK)", "ServiceType", "ServiceCategoryId (FK)", "1", "1..N", ("R", "L", 355), None),
    ("EquipmentType", "Id (PK)", "Equipment", "EquipmentTypeId (FK)", "1", "0..N", ("R", "L", 355), None),
    ("Role", "Id (PK)", "EmployeeRole", "RoleId (PK, FK)", "1", "0..N", ("R", "L", 355), None),

    # Внутрішні зв'язки Col 2
    ("ServiceType", "Id (PK)", "ServiceTariff", "ServiceTypeId (FK)", "1", "1..N", ("L", "L", 400), None),
    ("Employee", "Id (PK)", "EmployeeRole", "EmployeeId (PK, FK)", "1", "1..N", ("L", "L", 400), None),

    # Col 2 -> Col 3
    ("Aircraft", "Id (PK)", "FlightTurnaround", "AircraftId (FK)", "1", "0..N", ("R", "L", 715), None),
    ("Stand", "Id (PK)", "FlightTurnaround", "StandId (FK)", "0..1", "0..N", ("R", "L", 738), None),
    ("ServiceType", "Id (PK)", "ServiceOrder", "ServiceTypeId (FK)", "1", "0..N", ("R", "L", 738), None),
    ("Equipment", "Id (PK)", "EquipmentAssignment", "EquipmentId (FK)", "1", "0..N", ("R", "L", 725), None),
    ("Equipment", "Id (PK)", "EquipmentInspection", "EquipmentId (FK)", "1", "0..N", ("R", "L", 748), None),

    # Гілки від Employee з явними підписами ролей!
    ("Employee", "Id (PK)", "ServiceOrder", "DispatcherId (FK)", "1", "0..N", ("R", "L", 772), ("формує", 828, 672)),
    ("Employee", "Id (PK)", "EquipmentInspection", "InspectorId (FK)", "1", "0..N", ("R", "L", 796), ("перевіряє", 830, 1245)),
    ("Employee", "Id (PK)", "CrewAssignment", "EmployeeId (FK)", "1", "0..N", ("R", "L", 820), ("виконує", 836, 1468)),

    # Внутрішні зв'язки Col 3
    ("FlightTurnaround", "Id (PK)", "ServiceOrder", "TurnaroundId (FK)", "1", "0..N", ("L", "L", 854), None),
    ("ServiceOrder", "Id (PK)", "EquipmentAssignment", "ServiceOrderId (FK)", "1", "0..N", ("L", "L", 844), None),
    ("ServiceOrder", "Id (PK)", "CrewAssignment", "ServiceOrderId (FK)", "1", "0..N", ("L", "L", 864), None),

    # Col 2 -> Col 4
    ("HandlingContract", "Id (PK)", "Invoice", "ContractId (FK)", "1", "0..N", ("R", "L", 1185), None),
    ("ServiceTariff", "Id (PK)", "InvoiceLine", "TariffId (FK)", "1", "0..N",
     ("R", "L", [(715, 946), (715, 902), (1205, 902), (1205, 520)]), None),
    ("Employee", "Id (PK)", "Invoice", "IssuedById (FK)", "1", "0..N",
     ("R", "R", [(820, 1372), (820, 1640), (1675, 1640), (1675, 118)]), ("виставляє", 1638, 108)),
    ("Employee", "Id (PK)", "DelayIncident", "ReportedById (FK)", "1", "0..N",
     ("R", "L", [(820, 1372), (820, 1595), (1280, 1595), (1280, 1044)]), ("фіксує", 1316, 1036)),

    # Col 3 -> Col 4
    # ServiceOrder -> InvoiceLine (1 : 0..1) виходить трохи вище, ServiceOrder -> DelayIncident (0..1 : 0..N) виходить трохи нижче!
    ("ServiceOrder", "Id (PK)", "InvoiceLine", "ServiceOrderId (FK)", "1", "0..1", ("R", "L", 1230), None),
    ("FlightTurnaround", "Id (PK)", "DelayIncident", "TurnaroundId (FK)", "1", "0..N", ("R", "L", 1255), None),
    ("ServiceOrder", "Id (PK)", "DelayIncident", "ServiceOrderId (FK)", "0..1", "0..N", ("R", "L", 1305), None),

    # Внутрішні зв'язки Col 4
    ("Invoice", "Id (PK)", "InvoiceLine", "InvoiceId (FK)", "1", "1..N", ("R", "R", 1648), None),
    ("DelayCode", "Id (PK)", "DelayIncident", "DelayCodeId (FK)", "1", "0..N", ("R", "R", 1648), None),
]


def build_layout():
    tables = {}
    for name, col, attrs in ENTITIES:
        x = COL_X[col]
        y = CUSTOM_Y[name]
        h = HEADER_H + len(attrs) * ROW_H
        rows = {}
        for idx, (attr, is_key) in enumerate(attrs):
            ry = y + HEADER_H + idx * ROW_H
            rows[attr] = {
                "index": idx,
                "y_top": ry,
                "y_mid": ry + ROW_H / 2,
                "is_key": is_key,
            }
        tables[name] = {
            "name": name,
            "col": col,
            "x": x,
            "y": y,
            "w": TABLE_W,
            "h": h,
            "attrs": attrs,
            "rows": rows,
        }
    return tables


def get_edge_points(tables, rel):
    src_e, src_a, dst_e, dst_a, start_c, end_c, route, _ = rel
    exit_side, entry_side, spec = route

    st = tables[src_e]
    dt = tables[dst_e]
    sr = st["rows"][src_a]
    dr = dt["rows"][dst_a]

    sx = st["x"] + st["w"] if exit_side == "R" else st["x"]
    sy = sr["y_mid"]
    # Чітко розводимо два зв'язки з різною кардинальністю на правому краю ServiceOrder.Id (PK)
    if src_e == "ServiceOrder" and exit_side == "R":
        sy += -7 if dst_e == "InvoiceLine" else 7

    ex = dt["x"] + dt["w"] if entry_side == "R" else dt["x"]
    ey = dr["y_mid"]

    if isinstance(spec, (int, float)):
        pts = [(sx, sy), (spec, sy), (spec, ey), (ex, ey)]
    else:
        pts = [(sx, sy)]
        wpts = list(spec)
        wpts[0] = (wpts[0][0], sy)
        wpts[-1] = (wpts[-1][0], ey)
        pts.extend(wpts)
        pts.append((ex, ey))
    return pts


def generate_drawio(tables, out_path):
    mxfile = ET.Element("mxfile", host="app.diagrams.net", type="device")
    diagram = ET.SubElement(mxfile, "diagram", id="er_ground_handling", name="ER-Model")
    model = ET.SubElement(
        diagram, "mxGraphModel",
        dx="1720", dy="1720", grid="1", gridSize="10", guides="1",
        tooltips="1", connect="1", arrows="1", fold="1", page="1",
        pageScale="1", pageWidth="1720", pageHeight="1700", math="0", shadow="0"
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")

    row_cell_ids = {}
    cid = 10

    table_style = (
        "shape=table;startSize=30;container=1;collapsible=1;childLayout=tableLayout;"
        "fixedRows=1;rowLines=1;fontStyle=1;align=center;resizeLast=1;"
        "fillColor=#dae8fc;strokeColor=#6c8ebf;fontFamily=Helvetica;fontSize=12;"
    )
    row_style = (
        "shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;"
        "fillColor=none;collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];"
        "portConstraint=eastwest;top=0;left=0;right=0;bottom=1;"
    )
    cell_style_key = (
        "shape=partialRectangle;overflow=hidden;connectable=0;fillColor=none;"
        "top=0;left=0;bottom=0;right=0;fontStyle=1;align=left;spacingLeft=6;"
        "fontFamily=Helvetica;fontSize=11;"
    )
    cell_style_norm = (
        "shape=partialRectangle;overflow=hidden;connectable=0;fillColor=none;"
        "top=0;left=0;bottom=0;right=0;fontStyle=0;align=left;spacingLeft=6;"
        "fontFamily=Helvetica;fontSize=11;"
    )

    for name, t in tables.items():
        tid = f"tbl_{name}"
        tcell = ET.SubElement(root, "mxCell", id=tid, value=name, style=table_style, vertex="1", parent="1")
        ET.SubElement(
            tcell, "mxGeometry",
            x=str(t["x"]), y=str(t["y"]), width=str(t["w"]), height=str(t["h"]),
            **{"as": "geometry"}
        )

        for idx, (attr, is_key) in enumerate(t["attrs"]):
            rid = f"row_{name}_{idx}"
            row_cell_ids[(name, attr)] = rid
            rcell = ET.SubElement(root, "mxCell", id=rid, value="", style=row_style, vertex="1", parent=tid)
            ET.SubElement(
                rcell, "mxGeometry",
                y=str(HEADER_H + idx * ROW_H), width=str(t["w"]), height=str(ROW_H),
                **{"as": "geometry"}
            )
            cid += 1
            acell = ET.SubElement(
                root, "mxCell", id=f"attr_{cid}", value=attr,
                style=cell_style_key if is_key else cell_style_norm,
                vertex="1", parent=rid
            )
            ET.SubElement(
                acell, "mxGeometry",
                width=str(t["w"]), height=str(ROW_H),
                **{"as": "geometry"}
            )

    arrow_map = {
        "1": "ERmandOne",
        "0..1": "ERzeroToOne",
        "0..N": "ERzeroToMany",
        "1..N": "ERoneToMany",
    }

    for ridx, rel in enumerate(RELATIONS):
        src_e, src_a, dst_e, dst_a, start_c, end_c, route, label_spec = rel
        exit_side, entry_side, _ = route
        ex_x = "1" if exit_side == "R" else "0"
        en_x = "1" if entry_side == "R" else "0"
        ex_y = "0.5"
        if src_e == "ServiceOrder" and exit_side == "R":
            ex_y = "0.2" if dst_e == "InvoiceLine" else "0.8"

        lbl_val = label_spec[0] if label_spec else ""
        estyle = (
            f"edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;"
            f"exitX={ex_x};exitY={ex_y};exitDx=0;exitDy=0;entryX={en_x};entryY=0.5;entryDx=0;entryDy=0;"
            f"startArrow={arrow_map[start_c]};startFill=0;startSize=11;"
            f"endArrow={arrow_map[end_c]};endFill=0;endSize=11;"
            f"strokeColor=#222222;strokeWidth=1.25;fontFamily=Helvetica;fontSize=10;labelBackgroundColor=#ffffff;"
        )
        ecell = ET.SubElement(
            root, "mxCell",
            id=f"rel_{ridx}",
            value=lbl_val,
            style=estyle,
            edge="1",
            parent="1",
            source=row_cell_ids[(src_e, src_a)],
            target=row_cell_ids[(dst_e, dst_a)],
        )
        geom = ET.SubElement(ecell, "mxGeometry", relative="1", **{"as": "geometry"})
        pts = get_edge_points(tables, rel)
        if len(pts) > 2:
            arr = ET.SubElement(geom, "Array", **{"as": "points"})
            for px, py in pts[1:-1]:
                ET.SubElement(arr, "mxPoint", x=str(int(px)), y=str(int(py)))

    xml_str = minidom.parseString(ET.tostring(mxfile, encoding="utf-8")).toprettyxml(indent="  ")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(xml_str)


def draw_crows_foot_svg(x, y, direction, card):
    """Чіткі, контрастні символи Crow's Foot у SVG."""
    d = direction
    elems = []
    if card == "1":
        # Подвійна вертикальна риска (ERmandOne: ||)
        elems.append(f'<line x1="{x + d*6}" y1="{y-6}" x2="{x + d*6}" y2="{y+6}" stroke="#111" stroke-width="1.5"/>')
        elems.append(f'<line x1="{x + d*11}" y1="{y-6}" x2="{x + d*11}" y2="{y+6}" stroke="#111" stroke-width="1.5"/>')
    elif card == "0..1":
        # Вертикальна риска біля таблиці + чітке біле коло (ERzeroToOne: |o)
        elems.append(f'<line x1="{x + d*6}" y1="{y-6}" x2="{x + d*6}" y2="{y+6}" stroke="#111" stroke-width="1.5"/>')
        elems.append(f'<circle cx="{x + d*14.5}" cy="{y}" r="4.2" fill="#ffffff" stroke="#111" stroke-width="1.5"/>')
    elif card == "1..N":
        # Лапка біля таблиці + вертикальна риска (ERoneToMany: >|)
        elems.append(f'<line x1="{x}" y1="{y-6.5}" x2="{x + d*11}" y2="{y}" stroke="#111" stroke-width="1.5"/>')
        elems.append(f'<line x1="{x}" y1="{y+6.5}" x2="{x + d*11}" y2="{y}" stroke="#111" stroke-width="1.5"/>')
        elems.append(f'<line x1="{x + d*12}" y1="{y-6.5}" x2="{x + d*12}" y2="{y+6.5}" stroke="#111" stroke-width="1.5"/>')
    elif card == "0..N":
        # Лапка біля таблиці + чітке біле коло (ERzeroToMany: >o)
        elems.append(f'<line x1="{x}" y1="{y-6.5}" x2="{x + d*11}" y2="{y}" stroke="#111" stroke-width="1.5"/>')
        elems.append(f'<line x1="{x}" y1="{y+6.5}" x2="{x + d*11}" y2="{y}" stroke="#111" stroke-width="1.5"/>')
        elems.append(f'<circle cx="{x + d*17}" cy="{y}" r="4.2" fill="#ffffff" stroke="#111" stroke-width="1.5"/>')
    return "\n  ".join(elems)


def generate_svg(tables, out_path):
    W, H = 1720, 1700
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        '  <defs>',
        '    <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">',
        '      <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#f2f4f7" stroke-width="0.8"/>',
        '    </pattern>',
        '  </defs>',
        f'  <rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'  <rect width="{W}" height="{H}" fill="url(#grid)"/>',
    ]

    # 1. Лінії зв'язків + Crow's Foot
    for rel in RELATIONS:
        src_e, src_a, dst_e, dst_a, start_c, end_c, route, label_spec = rel
        exit_side, entry_side, _ = route
        pts = get_edge_points(tables, rel)
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        lines.append(
            f'  <polyline points="{pts_str}" fill="none" stroke="#222222" stroke-width="1.35" stroke-linejoin="miter"/>'
        )
        sx, sy = pts[0]
        ex, ey = pts[-1]
        s_dir = 1 if exit_side == "R" else -1
        e_dir = 1 if entry_side == "R" else -1
        lines.append("  " + draw_crows_foot_svg(sx, sy, s_dir, start_c))
        lines.append("  " + draw_crows_foot_svg(ex, ey, e_dir, end_c))

    # 2. Таблиці поверх ліній
    for name, t in tables.items():
        x, y, w, h = t["x"], t["y"], t["w"], t["h"]
        lines.append(
            f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="#5b84b1" stroke-width="1.5"/>'
        )
        lines.append(
            f'  <rect x="{x}" y="{y}" width="{w}" height="{HEADER_H}" fill="#dae8fc" stroke="#5b84b1" stroke-width="1.5"/>'
        )
        lines.append(
            f'  <text x="{x + w/2}" y="{y + 20}" text-anchor="middle" '
            f'font-family="DejaVu Sans, Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#111111">{name}</text>'
        )
        for idx, (attr, is_key) in enumerate(t["attrs"]):
            ry = y + HEADER_H + idx * ROW_H
            if idx > 0:
                lines.append(
                    f'  <line x1="{x}" y1="{ry}" x2="{x + w}" y2="{ry}" stroke="#c8d6e5" stroke-width="0.9"/>'
                )
            fw = "bold" if is_key else "normal"
            lines.append(
                f'  <text x="{x + 8}" y="{ry + 16}" font-family="DejaVu Sans, Helvetica, Arial, sans-serif" '
                f'font-size="11.5" font-weight="{fw}" fill="#1a1a1a">{attr}</text>'
            )

    # 3. Підписи ролей зв'язків (поверх ліній із білою підкладкою)
    for rel in RELATIONS:
        label_spec = rel[7]
        if label_spec:
            txt, lx, ly = label_spec
            bw = len(txt) * 6.8 + 10
            lines.append(
                f'  <rect x="{lx - bw/2:.1f}" y="{ly - 11:.1f}" width="{bw:.1f}" height="15" rx="2" fill="#ffffff" stroke="#d0d7de" stroke-width="0.7"/>'
            )
            lines.append(
                f'  <text x="{lx}" y="{ly}" text-anchor="middle" font-family="DejaVu Sans, Helvetica, Arial, sans-serif" '
                f'font-size="10.5" font-style="italic" fill="#1a1a1a">{txt}</text>'
            )

    lines.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root_dir, "diagrams")
    os.makedirs(out_dir, exist_ok=True)
    tables = build_layout()
    drawio_path = os.path.join(out_dir, "er_model.drawio")
    svg_path = os.path.join(out_dir, "er_model.svg")
    generate_drawio(tables, drawio_path)
    generate_svg(tables, svg_path)
    print(f"Generated {len(tables)} entities and {len(RELATIONS)} relations.")


if __name__ == "__main__":
    main()
