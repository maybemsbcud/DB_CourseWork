#!/usr/bin/env python3
"""
Генератор фізичної діаграми схеми БД (diagrams/db_schema.svg та diagrams/db_schema.png)
безпосередньо з живого системного каталогу PostgreSQL (information_schema + pg_constraint)
без зовнішніх pip-залежностей (через psql -AtF $'\t' та rsvg-convert).
"""

from __future__ import annotations

import html
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ColumnMeta:
    name: str
    pg_type: str
    is_pk: bool = False
    is_fk: bool = False
    is_uq: bool = False
    is_uq_comp: bool = False
    is_nn: bool = False
    is_gen: bool = False


@dataclass
class ForeignKeyMeta:
    conname: str
    src_table: str
    src_col: str
    dst_table: str
    dst_col: str
    on_delete: str


@dataclass
class TableMeta:
    name: str
    columns: list[ColumnMeta] = field(default_factory=list)
    chk_count: int = 0
    excl_count: int = 0


def run_psql_query(sql: str) -> list[list[str]]:
    """Виконує SQL-запит через psql -AtF '\t' і повертає рядки у вигляді списку полів."""
    env = os.environ.copy()
    env.setdefault("PGHOST", "127.0.0.1")
    env.setdefault("PGPORT", "5433")
    env.setdefault("PGDATABASE", "airport_ground_handling")
    env.setdefault("PGUSER", "postgres")
    env.setdefault("PGPASSWORD", "postgres_dev_password_change_me")

    cmd = [
        "psql",
        "-X",
        "-A",
        "-t",
        "-F",
        "\t",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        sql,
    ]
    res = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    rows: list[list[str]] = []
    for line in res.stdout.splitlines():
        if line.strip():
            rows.append(line.split("\t"))
    return rows


def format_pg_type(
    data_type: str,
    udt_name: str,
    char_len: str,
    num_prec: str,
    num_scale: str,
) -> str:
    """Перетворює метадані information_schema у читабельний тип PostgreSQL."""
    dt = data_type.lower()
    if dt == "character varying":
        return f"VARCHAR({char_len})" if char_len else "VARCHAR"
    if dt == "numeric":
        if num_prec and num_scale:
            return f"NUMERIC({num_prec},{num_scale})"
        return "NUMERIC"
    if dt == "timestamp with time zone":
        return "TIMESTAMPTZ"
    if dt == "bigint":
        return "BIGINT"
    if dt == "smallint":
        return "SMALLINT"
    if dt == "integer":
        return "INTEGER"
    if dt == "boolean":
        return "BOOLEAN"
    if dt == "date":
        return "DATE"
    if dt == "text":
        return "TEXT"
    return udt_name.upper()


def load_catalog_metadata() -> tuple[dict[str, TableMeta], list[ForeignKeyMeta]]:
    """Зчитує 24 таблиці, стовпці, типи, обмеження та 30 FK із живого каталогу PostgreSQL."""
    cols_sql = """
        SELECT
            c.table_name,
            c.column_name,
            c.data_type,
            c.udt_name,
            COALESCE(c.character_maximum_length::TEXT, ''),
            COALESCE(c.numeric_precision::TEXT, ''),
            COALESCE(c.numeric_scale::TEXT, ''),
            c.is_nullable,
            c.is_generated
        FROM information_schema.columns c
        JOIN information_schema.tables t
          ON t.table_schema = c.table_schema AND t.table_name = c.table_name
        WHERE c.table_schema = 'public'
          AND t.table_type = 'BASE TABLE'
        ORDER BY c.table_name, c.ordinal_position;
    """
    tables: dict[str, TableMeta] = {}
    col_index: dict[tuple[str, str], ColumnMeta] = {}

    for row in run_psql_query(cols_sql):
        tname, cname, dtype, udt, clen, nprec, nscale, is_null, is_gen = row
        if tname not in tables:
            tables[tname] = TableMeta(name=tname)
        cm = ColumnMeta(
            name=cname,
            pg_type=format_pg_type(dtype, udt, clen, nprec, nscale),
            is_nn=(is_null == "NO"),
            is_gen=(is_gen == "ALWAYS"),
        )
        tables[tname].columns.append(cm)
        col_index[(tname, cname)] = cm

    # Первинні та унікальні ключі
    pk_uq_sql = """
        SELECT
            cls.relname AS table_name,
            con.contype,
            att.attname AS column_name,
            cardinality(con.conkey) AS key_len
        FROM pg_constraint con
        JOIN pg_class cls ON cls.oid = con.conrelid
        JOIN pg_namespace nsp ON nsp.oid = cls.relnamespace
        JOIN LATERAL unnest(con.conkey) AS k(attnum) ON TRUE
        JOIN pg_attribute att ON att.attrelid = cls.oid AND att.attnum = k.attnum
        WHERE nsp.nspname = 'public'
          AND con.contype IN ('p', 'u');
    """
    for tname, contype, cname, key_len_str in run_psql_query(pk_uq_sql):
        cm = col_index.get((tname, cname))
        if cm is None:
            continue
        key_len = int(key_len_str)
        if contype == "p":
            cm.is_pk = True
        elif contype == "u":
            if key_len == 1:
                cm.is_uq = True
            else:
                cm.is_uq_comp = True

    # Підрахунок CHECK та EXCLUDE обмежень на таблицю
    chk_sql = """
        SELECT
            cls.relname AS table_name,
            con.contype,
            COUNT(*)
        FROM pg_constraint con
        JOIN pg_class cls ON cls.oid = con.conrelid
        JOIN pg_namespace nsp ON nsp.oid = cls.relnamespace
        WHERE nsp.nspname = 'public'
          AND con.contype IN ('c', 'x')
        GROUP BY cls.relname, con.contype;
    """
    for tname, contype, cnt_str in run_psql_query(chk_sql):
        if tname in tables:
            if contype == "c":
                tables[tname].chk_count = int(cnt_str)
            elif contype == "x":
                tables[tname].excl_count = int(cnt_str)

    # Зовнішні ключі (30 FK)
    fk_sql = """
        SELECT
            con.conname,
            src_cls.relname AS src_table,
            src_att.attname AS src_col,
            dst_cls.relname AS dst_table,
            dst_att.attname AS dst_col,
            CASE con.confdeltype
                WHEN 'r' THEN 'RESTRICT'
                WHEN 'c' THEN 'CASCADE'
                WHEN 'n' THEN 'SET NULL'
                ELSE 'NO ACTION'
            END AS on_delete
        FROM pg_constraint con
        JOIN pg_class src_cls ON src_cls.oid = con.conrelid
        JOIN pg_namespace nsp ON nsp.oid = src_cls.relnamespace
        JOIN pg_class dst_cls ON dst_cls.oid = con.confrelid
        JOIN pg_attribute src_att ON src_att.attrelid = con.conrelid AND src_att.attnum = con.conkey[1]
        JOIN pg_attribute dst_att ON dst_att.attrelid = con.confrelid AND dst_att.attnum = con.confkey[1]
        WHERE nsp.nspname = 'public'
          AND con.contype = 'f'
        ORDER BY src_cls.relname, con.conname;
    """
    fks: list[ForeignKeyMeta] = []
    for conname, st, sc, dt, dc, on_del in run_psql_query(fk_sql):
        fks.append(ForeignKeyMeta(conname, st, sc, dt, dc, on_del))
        cm = col_index.get((st, sc))
        if cm is not None:
            cm.is_fk = True

    return tables, fks


# 4-колонковий макет (24 таблиці в логічному порядку потоків FK зліва направо)
COLUMN_GROUPS: list[tuple[str, list[str]]] = [
    ("1. Довідники та ролі", [
        "airline",
        "aircraft_type",
        "terminal",
        "stand_type",
        "role",
        "service_category",
        "equipment_type",
    ]),
    ("2. Флот, інфраструктура, персонал", [
        "handling_contract",
        "aircraft",
        "stand",
        "employee",
        "employee_role",
        "equipment",
        "service_type",
    ]),
    ("3. Тарифи, огляди, візити, наряди", [
        "service_tariff",
        "equipment_inspection",
        "flight_turnaround",
        "service_order",
        "delay_code",
    ]),
    ("4. Призначення, затримки, білінг", [
        "crew_assignment",
        "equipment_assignment",
        "delay_incident",
        "invoice",
        "invoice_line",
    ]),
]

COL_COLORS = {
    0: ("#e8f1fa", "#2b5b84"),
    1: ("#eaf5ef", "#236b47"),
    2: ("#fff4e5", "#9a5b13"),
    3: ("#f4ecfa", "#5d3587"),
}


def build_svg(tables: dict[str, TableMeta], fks: list[ForeignKeyMeta]) -> str:
    """Будує деталізовану фізичну діаграму схеми БД у форматі SVG."""
    card_w = 430
    header_h = 34
    row_h = 22
    footer_h = 22
    v_gap = 28
    col_x = [60, 650, 1240, 1830]
    top_y = 98

    # Позиціонування карток таблиць
    layout: dict[str, dict[str, object]] = {}
    col_heights: list[int] = []

    for c_idx, (_, tnames) in enumerate(COLUMN_GROUPS):
        y = top_y
        for tname in tnames:
            tmeta = tables[tname]
            h = header_h + len(tmeta.columns) * row_h + footer_h
            col_y_map = {
                cm.name: y + header_h + r_idx * row_h + row_h / 2.0
                for r_idx, cm in enumerate(tmeta.columns)
            }
            layout[tname] = {
                "col": c_idx,
                "x": col_x[c_idx],
                "y": y,
                "w": card_w,
                "h": h,
                "col_y": col_y_map,
            }
            y += h + v_gap
        col_heights.append(y)

    # Усі таблиці з БД мають бути на діаграмі
    missing = set(tables.keys()) - set(layout.keys())
    if missing:
        raise RuntimeError(f"Таблиці відсутні у макеті: {sorted(missing)}")

    canvas_w = col_x[-1] + card_w + 90
    canvas_h = max(col_heights) + 60

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" '
        f'viewBox="0 0 {canvas_w} {canvas_h}">',
        "  <defs>",
        '    <pattern id="bgGrid" width="24" height="24" patternUnits="userSpaceOnUse">',
        '      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#f0f3f7" stroke-width="1"/>',
        "    </pattern>",
        '    <filter id="cardShadow" x="-2%" y="-2%" width="104%" height="106%">',
        '      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#1e293b" flood-opacity="0.08"/>',
        "    </filter>",
        "  </defs>",
        f'  <rect width="{canvas_w}" height="{canvas_h}" fill="#f8fafc"/>',
        f'  <rect width="{canvas_w}" height="{canvas_h}" fill="url(#bgGrid)"/>',
        # Компактна інформаційна смуга з джерелом і легендою (назва рисунка за ДСТУ під рисунком)
        f'  <rect x="40" y="16" width="{canvas_w - 80}" height="40" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>',
        f'  <text x="60" y="40" font-family="DejaVu Sans, Arial, sans-serif" font-size="12" fill="#475569">'
        f"Джерело: живий каталог PostgreSQL 16 (24 таблиці, {len(fks)} зовнішніх ключів, 25 послідовностей, розширення btree_gist)"
        "</text>",
    ]

    # Легенда бейджів у правому боці верхньої смуги
    legend_items = [
        ("PK", "#fef3c7", "#b45309", "первинний", 72),
        ("FK", "#dbeafe", "#1d4ed8", "зовнішній", 72),
        ("UQ", "#ede9fe", "#6d28d9", "UNIQUE", 56),
        ("UQ+", "#fce7f3", "#9d174d", "складений UNIQUE", 122),
        ("NN", "#e2e8f0", "#334155", "NOT NULL", 68),
        ("GEN", "#dcfce7", "#15803d", "GENERATED", 78),
    ]
    total_legend_w = sum(38 + 6 + txt_w + 14 for _, _, _, _, txt_w in legend_items)
    lx = canvas_w - 40 - total_legend_w - 12
    for lbl, bg, fg, desc, txt_w in legend_items:
        parts.append(
            f'  <rect x="{lx}" y="26" width="38" height="20" rx="4" fill="{bg}" stroke="{fg}" stroke-width="0.9"/>'
        )
        parts.append(
            f'  <text x="{lx + 19}" y="40" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" '
            f'font-size="11" font-weight="bold" fill="{fg}">{lbl}</text>'
        )
        parts.append(
            f'  <text x="{lx + 44}" y="40" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="11" fill="#334155">{html.escape(desc)}</text>'
        )
        lx += 38 + 6 + txt_w + 14

    # Підписи 4 логічних колонок
    for c_idx, (grp_title, _) in enumerate(COLUMN_GROUPS):
        bg, fg = COL_COLORS[c_idx]
        cx = col_x[c_idx]
        parts.append(
            f'  <rect x="{cx}" y="68" width="{card_w}" height="22" rx="4" fill="{bg}" stroke="{fg}" stroke-width="0.9"/>'
        )
        parts.append(
            f'  <text x="{cx + card_w / 2}" y="83" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif" '
            f'font-size="12" font-weight="bold" fill="{fg}">{html.escape(grp_title)}</text>'
        )

    # 1. Ортогональні лінії 30 FK (малюються під картками)
    palette = ["#3b82f6", "#0f766e", "#7c3aed", "#d97706", "#0284c7", "#4f46e5"]
    gap_counters = {0: 0, 1: 0, 2: 0, "same_0": 0, "same_1": 0, "same_2": 0, "same_3": 0}

    fk_svg_lines: list[str] = []
    fk_markers: list[str] = []

    for f_idx, fk in enumerate(fks):
        src_l = layout[fk.src_table]
        dst_l = layout[fk.dst_table]
        s_col = int(src_l["col"])  # type: ignore[arg-type]
        d_col = int(dst_l["col"])  # type: ignore[arg-type]
        sy = float(src_l["col_y"][fk.src_col])  # type: ignore[index]
        dy = float(dst_l["col_y"][fk.dst_col])  # type: ignore[index]

        sx_left = float(src_l["x"])  # type: ignore[arg-type]
        sx_right = sx_left + card_w
        dx_left = float(dst_l["x"])  # type: ignore[arg-type]
        dx_right = dx_left + card_w

        color = palette[f_idx % len(palette)]
        dash = ' stroke-dasharray="5,3"' if fk.on_delete == "CASCADE" else ""

        if d_col < s_col:
            # Звичний напрямок: батько зліва (dst), дитина справа (src)
            channel_idx = d_col if s_col - d_col == 1 else d_col
            slot = gap_counters.get(channel_idx, 0)
            gap_counters[channel_idx] = slot + 1
            if s_col - d_col == 1:
                x1, x2 = dx_right, sx_left
                lane_x = x1 + 22 + (slot % 14) * 9.5
            else:
                # Довгий переліт через 2 колонки — проходимо правим краєм каналу d_col і під картками не перекриваємо
                x1, x2 = dx_right, sx_left
                lane_x = dx_right + 16 + (slot % 10) * 8.0
            pts = [(x1, dy), (lane_x, dy), (lane_x, sy), (x2, sy)]
            dst_pt = (x1, dy)
            src_pt = (x2, sy)
        elif d_col == s_col:
            # У тій самій колонці: обхід ліворуч від картки
            skey = f"same_{s_col}"
            slot = gap_counters[skey]
            gap_counters[skey] = slot + 1
            lane_x = dx_left - 18 - slot * 8
            pts = [(dx_left, dy), (lane_x, dy), (lane_x, sy), (sx_left, sy)]
            dst_pt = (dx_left, dy)
            src_pt = (sx_left, sy)
        else:
            # Батько правіше за дитину (не очікується, але оброблено коректно)
            pts = [(dx_left, dy), (dx_left - 24, dy), (dx_left - 24, sy), (sx_right, sy)]
            dst_pt = (dx_left, dy)
            src_pt = (sx_right, sy)

        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        fk_svg_lines.append(
            f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="1.45" '
            f'stroke-opacity="0.82"{dash}/>'
        )
        # Маркер (1) на боці батьківської таблиці (PK) та точка FK на боці дочірньої
        fk_markers.append(
            f'  <circle cx="{dst_pt[0]:.1f}" cy="{dst_pt[1]:.1f}" r="3.6" fill="#ffffff" stroke="{color}" stroke-width="1.6"/>'
        )
        fk_markers.append(
            f'  <circle cx="{src_pt[0]:.1f}" cy="{src_pt[1]:.1f}" r="3.2" fill="{color}"/>'
        )

    parts.extend(fk_svg_lines)

    # 2. Картки 24 таблиць поверх ліній
    for c_idx, (_, tnames) in enumerate(COLUMN_GROUPS):
        hdr_bg, hdr_fg = COL_COLORS[c_idx]
        for tname in tnames:
            tmeta = tables[tname]
            linfo = layout[tname]
            x = int(linfo["x"])  # type: ignore[arg-type]
            y = int(linfo["y"])  # type: ignore[arg-type]
            w = int(linfo["w"])  # type: ignore[arg-type]
            h = int(linfo["h"])  # type: ignore[arg-type]

            parts.append(
                f'  <g filter="url(#cardShadow)">'
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="{hdr_fg}" stroke-width="1.35"/>'
                f"</g>"
            )
            parts.append(
                f'  <rect x="{x}" y="{y}" width="{w}" height="{header_h}" rx="6" fill="{hdr_bg}" stroke="{hdr_fg}" stroke-width="1.35"/>'
            )
            parts.append(
                f'  <rect x="{x + 1}" y="{y + header_h - 6}" width="{w - 2}" height="6" fill="{hdr_bg}"/>'
            )
            parts.append(
                f'  <line x1="{x}" y1="{y + header_h}" x2="{x + w}" y2="{y + header_h}" stroke="{hdr_fg}" stroke-width="1.1"/>'
            )
            parts.append(
                f'  <text x="{x + 12}" y="{y + 22}" font-family="DejaVu Sans Mono, monospace" '
                f'font-size="13.5" font-weight="bold" fill="#0f172a">{html.escape(tname)}</text>'
            )
            parts.append(
                f'  <text x="{x + w - 12}" y="{y + 21}" text-anchor="end" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="10.5" fill="{hdr_fg}">{len(tmeta.columns)} cols</text>'
            )

            for r_idx, cm in enumerate(tmeta.columns):
                ry = y + header_h + r_idx * row_h
                if r_idx > 0:
                    parts.append(
                        f'  <line x1="{x + 1}" y1="{ry}" x2="{x + w - 1}" y2="{ry}" stroke="#e2e8f0" stroke-width="0.8"/>'
                    )

                # Бейджі ліворуч (PK, FK, UQ, UQ+, GEN, NN)
                badges: list[tuple[str, str, str]] = []
                if cm.is_pk:
                    badges.append(("PK", "#fef3c7", "#b45309"))
                if cm.is_fk:
                    badges.append(("FK", "#dbeafe", "#1d4ed8"))
                if cm.is_uq and not cm.is_pk:
                    badges.append(("UQ", "#ede9fe", "#6d28d9"))
                if cm.is_uq_comp and not cm.is_pk:
                    badges.append(("UQ+", "#fce7f3", "#9d174d"))
                if cm.is_gen:
                    badges.append(("GEN", "#dcfce7", "#15803d"))
                elif cm.is_nn and not cm.is_pk:
                    badges.append(("NN", "#f1f5f9", "#475569"))

                bx = x + 8
                for b_txt, b_bg, b_fg in badges[:3]:
                    bw = 26 if len(b_txt) <= 2 else 30
                    parts.append(
                        f'  <rect x="{bx}" y="{ry + 4}" width="{bw}" height="14" rx="3" fill="{b_bg}" stroke="{b_fg}" stroke-width="0.6"/>'
                    )
                    parts.append(
                        f'  <text x="{bx + bw / 2}" y="{ry + 14.5}" text-anchor="middle" '
                        f'font-family="DejaVu Sans Mono, monospace" font-size="8.5" font-weight="bold" fill="{b_fg}">{b_txt}</text>'
                    )
                    bx += bw + 3

                name_x = x + 104
                fw = "bold" if (cm.is_pk or cm.is_fk) else "normal"
                parts.append(
                    f'  <text x="{name_x}" y="{ry + 15}" font-family="DejaVu Sans Mono, monospace" '
                    f'font-size="11" font-weight="{fw}" fill="#0f172a">{html.escape(cm.name)}</text>'
                )
                parts.append(
                    f'  <text x="{x + w - 10}" y="{ry + 15}" text-anchor="end" font-family="DejaVu Sans Mono, monospace" '
                    f'font-size="10.5" fill="#475569">{html.escape(cm.pg_type)}</text>'
                )

            # Підвал картки із сумарними CHECK / EXCLUDE обмеженнями
            fy = y + header_h + len(tmeta.columns) * row_h
            parts.append(
                f'  <rect x="{x + 1}" y="{fy}" width="{w - 2}" height="{footer_h - 1}" rx="4" fill="#f8fafc"/>'
            )
            parts.append(
                f'  <line x1="{x + 1}" y1="{fy}" x2="{x + w - 1}" y2="{fy}" stroke="#cbd5e1" stroke-width="0.9"/>'
            )
            excl_txt = f" | EXCLUDE: {tmeta.excl_count}" if tmeta.excl_count else ""
            parts.append(
                f'  <text x="{x + 10}" y="{fy + 15}" font-family="DejaVu Sans Mono, monospace" '
                f'font-size="10" fill="#64748b">CHECK: {tmeta.chk_count}{excl_txt}</text>'
            )

    # Маркери кінців зв’язків поверх меж карток
    parts.extend(fk_markers)
    parts.append("</svg>")
    return "\n".join(parts)


def convert_svg_to_png(svg_path: Path, png_path: Path, width: int = 3200) -> str:
    """Конвертує SVG у PNG високої роздільності через доступний системний конвертер."""
    if rsvg := shutil.which("rsvg-convert"):
        subprocess.run([rsvg, "-w", str(width), "-o", str(png_path), str(svg_path)], check=True)
        return "rsvg-convert"
    if inkscape := shutil.which("inkscape"):
        subprocess.run([inkscape, str(svg_path), f"--export-filename={png_path}", f"--export-width={width}"], check=True)
        return "inkscape"
    try:
        import cairosvg  # type: ignore[import-not-found]
        cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), output_width=width)
        return "cairosvg"
    except ImportError:
        pass
    for chrome_bin in ("chromium", "chromium-browser", "google-chrome"):
        if chrome := shutil.which(chrome_bin):
            subprocess.run(
                [chrome, "--headless", "--disable-gpu", f"--screenshot={png_path}", f"--window-size={width},2400", svg_path.as_uri()],
                check=True,
            )
            return chrome_bin
    for im_bin in ("magick", "convert"):
        if im := shutil.which(im_bin):
            subprocess.run([im, "-density", "200", str(svg_path), "-resize", f"{width}x", str(png_path)], check=True)
            return im_bin
    raise RuntimeError("Не знайдено жодного інструмента для конвертації SVG у PNG (rsvg-convert/inkscape/cairosvg/chrome/magick).")


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    diag_dir = root_dir / "diagrams"
    diag_dir.mkdir(parents=True, exist_ok=True)

    tables, fks = load_catalog_metadata()
    svg_content = build_svg(tables, fks)

    svg_path = diag_dir / "db_schema.svg"
    png_path = diag_dir / "db_schema.png"
    svg_path.write_text(svg_content, encoding="utf-8")

    converter = convert_svg_to_png(svg_path, png_path, width=3200)

    if not svg_path.exists() or svg_path.stat().st_size == 0:
        raise RuntimeError("diagrams/db_schema.svg порожній або не створений")
    if not png_path.exists() or png_path.stat().st_size == 0:
        raise RuntimeError("diagrams/db_schema.png порожній або не створений")

    print(
        f"Generated {svg_path.name} ({svg_path.stat().st_size:,} bytes) and "
        f"{png_path.name} ({png_path.stat().st_size:,} bytes) via {converter} "
        f"[{len(tables)} tables, {len(fks)} FKs]"
    )


if __name__ == "__main__":
    main()
