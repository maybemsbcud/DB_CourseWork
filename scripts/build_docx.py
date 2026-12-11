#!/usr/bin/env python3
"""
Генератор першої частини пояснювальної записки (docs/coursework_part1.docx)
за ДСТУ 3008:2015 та методичкою КПІ (сувора безколірність, без заливок та зайвого жирного):
- Титульний аркуш (1 сторінка, без перенесення ліній підкреслення)
- Розділ 1.1 Опис предметного середовища (прямий шрифт без жирного у прозі/таблицях, єдине тире –)
- Розділ 3 Побудова ER-моделі (Таблиці 3.1–3.3, Рисунок 3.1 на альбомній сторінці)
- Вбудований пост-генераційний аудит ДСТУ 3008:2015
"""

from __future__ import annotations

import os
import re
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Mm, Pt, RGBColor


def set_run_font(run, font_name: str = "Times New Roman", size_pt: float = 14.0,
                 bold: bool = False, italic: bool = False, underline: bool = False) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), font_name)


def set_cell_margins(cell, top=50, bottom=50, left=80, right=80):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color="000000", sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def remove_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_page_number_to_header(section, suppress_first=False):
    """Нумерація сторінок зверху у правому куті (ДСТУ 3008:2015)."""
    section.different_first_page_header_footer = suppress_first
    header = section.header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    for fld_type, instr in [("begin", None), (None, "PAGE"), ("separate", None), ("end", None)]:
        run = p.add_run()
        set_run_font(run, "Times New Roman", 14.0)
        if fld_type:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), fld_type)
            run._r.append(fc)
        if instr:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = instr
            run._r.append(it)


def add_formatted_runs(p, text, font_size=14, base_bold=False, base_italic=False):
    """Очищує ** та ` і замінює — на –, рендерячи без напівжирного у прозі/таблицях."""
    clean_text = text.replace("`", "").replace("**", "").replace("—", "–")
    if not clean_text:
        return
    r = p.add_run(clean_text)
    set_run_font(r, "Times New Roman", float(font_size), bold=base_bold, italic=base_italic)


def add_body_paragraph(doc, text, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=0, space_before=0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(1.25) if indent else Cm(0)
    add_formatted_runs(p, text, font_size=14, base_bold=False)
    return p


def add_chapter_heading(doc, text, page_break=True):
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(12)
    pf.first_line_indent = Cm(0)
    pf.page_break_before = page_break
    pf.keep_with_next = True
    r = p.add_run(text.replace("`", "").replace("**", "").replace("—", "–").upper())
    set_run_font(r, "Times New Roman", 14.0, bold=True)
    return p


def add_sub_heading(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.first_line_indent = Cm(1.25)
    pf.keep_with_next = True
    r = p.add_run(text.replace("`", "").replace("**", "").replace("—", "–"))
    set_run_font(r, "Times New Roman", 14.0, bold=True)
    return p


def add_sub_sub_heading(doc, text):
    p = doc.add_paragraph(style="Heading 3")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(8)
    pf.space_after = Pt(4)
    pf.first_line_indent = Cm(1.25)
    pf.keep_with_next = True
    r = p.add_run(text.replace("`", "").replace("**", "").replace("—", "–"))
    set_run_font(r, "Times New Roman", 14.0, bold=True)
    return p


def configure_dstu_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    rPr_n = normal.element.get_or_add_rPr()
    rFonts_n = rPr_n.find(qn("w:rFonts"))
    if rFonts_n is None:
        rFonts_n = OxmlElement("w:rFonts")
        rPr_n.insert(0, rFonts_n)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts_n.set(qn(attr), "Times New Roman")

    for style_name, align, sb, sa, ind, pbb in (
        ("Heading 1", WD_ALIGN_PARAGRAPH.CENTER, 0, 12, 0.0, True),
        ("Heading 2", WD_ALIGN_PARAGRAPH.LEFT, 12, 6, 1.25, False),
        ("Heading 3", WD_ALIGN_PARAGRAPH.LEFT, 8, 4, 1.25, False),
    ):
        st = doc.styles[style_name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(14)
        st.font.bold = True
        st.font.italic = False
        st.font.color.rgb = RGBColor(0, 0, 0)
        rPr = st.element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.insert(0, rFonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rFonts.set(qn(attr), "Times New Roman")
        pf = st.paragraph_format
        pf.alignment = align
        pf.line_spacing = 1.5
        pf.space_before = Pt(sb)
        pf.space_after = Pt(sa)
        pf.first_line_indent = Cm(ind)
        pf.page_break_before = pbb
        pf.keep_with_next = True


def add_title_page(doc):
    """Титульний аркуш за Додатком А методички КПІ (гарантовано 1 сторінка, без переносу ліній)."""
    def tp_line(text, size=14, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=0, underline=False):
        p = doc.add_paragraph()
        p.alignment = align
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.first_line_indent = Cm(0)
        r = p.add_run(text)
        set_run_font(r, "Times New Roman", float(size), bold=bold, underline=underline)
        return p

    tp_line("НАЦІОНАЛЬНИЙ ТЕХНІЧНИЙ УНІВЕРСИТЕТ УКРАЇНИ", size=14)
    tp_line("«КИЇВСЬКИЙ ПОЛІТЕХНІЧНИЙ ІНСТИТУТ", size=14)
    tp_line("ІМЕНІ ІГОРЯ СІКОРСЬКОГО»", size=14, space_after=6)

    tp_line("ФАКУЛЬТЕТ ІНФОРМАТИКИ ТА ОБЧИСЛЮВАЛЬНОЇ ТЕХНІКИ", size=14, underline=True)
    tp_line("(повна назва інституту/факультету)", size=10, space_after=6)

    tp_line("КАФЕДРА інформатики та програмної інженерії", size=14, underline=True)
    tp_line("(повна назва кафедри)", size=10, space_after=22)

    tp_line("КУРСОВА РОБОТА", size=16, bold=True, space_after=4)
    p_disc = doc.add_paragraph()
    p_disc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_disc.paragraph_format.line_spacing = 1.1
    p_disc.paragraph_format.space_after = Pt(0)
    r1 = p_disc.add_run("з дисципліни ")
    set_run_font(r1, "Times New Roman", 14)
    r2 = p_disc.add_run("«Бази даних»")
    set_run_font(r2, "Times New Roman", 14, underline=True)
    tp_line("(назва дисципліни)", size=10, space_after=12)

    p_topic = doc.add_paragraph()
    p_topic.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_topic.paragraph_format.line_spacing = 1.2
    p_topic.paragraph_format.space_after = Pt(18)
    r_lbl = p_topic.add_run("на тему: ")
    set_run_font(r_lbl, "Times New Roman", 14)
    r_val = p_topic.add_run("База даних наземного обслуговування повітряних суден в аеропорту")
    set_run_font(r_val, "Times New Roman", 14, bold=False, underline=True)

    # Правий блок: студент, керівник, оцінка
    t_info = doc.add_table(rows=1, cols=2)
    t_info.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(t_info)
    t_info.autofit = False
    t_info.columns[0].width = Cm(8.0)
    t_info.columns[1].width = Cm(10.0)
    c_right = t_info.cell(0, 1)
    c_right.paragraphs[0].text = ""

    def add_right_line(parts, space_after=2):
        p = c_right.add_paragraph() if c_right.paragraphs[0].text or len(c_right.paragraphs[0].runs) else c_right.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        for txt, sz, u, b in parts:
            r = p.add_run(txt)
            set_run_font(r, "Times New Roman", float(sz), bold=False, underline=u)

    add_right_line([("Студента ", 13, False, False), (" 2 ", 13, True, False), (" курсу ", 13, False, False), (" ІП-56 ", 13, True, False), (" групи", 13, False, False)])
    add_right_line([("спеціальності ", 13, False, False), ("121 «Інженерія програмного забезпечення»", 13, True, False)])
    add_right_line([("Левченка Данила ____________", 13, True, False)], space_after=0)
    add_right_line([("              (прізвище та ініціали)", 9, False, False)], space_after=6)
    add_right_line([("Керівник _______________________", 13, False, False)], space_after=0)
    add_right_line([("_______________________________", 13, False, False)], space_after=0)
    add_right_line([("(посада, вчене звання, науковий ступінь, прізвище та ініціали)", 9, False, False)], space_after=6)
    add_right_line([("Національна шкала _______________", 13, False, False)], space_after=2)
    add_right_line([("Кількість балів: _____ Оцінка ECTS ____", 13, False, False)], space_after=4)

    # Блок "Члени комісії"
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(14)
    p_sp.paragraph_format.space_after = Pt(0)

    t_comm = doc.add_table(rows=3, cols=3)
    t_comm.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(t_comm)
    t_comm.autofit = False
    widths = [Cm(3.4), Cm(4.2), Cm(10.4)]
    for i in range(3):
        row = t_comm.rows[i]
        set_row_cant_split(row)
        for j, w in enumerate(widths):
            row.cells[j].width = w
            set_cell_margins(row.cells[j], top=20, bottom=20, left=40, right=40)
        p0 = row.cells[0].paragraphs[0]
        p0.paragraph_format.line_spacing = 1.05
        p0.paragraph_format.space_after = Pt(2)
        set_run_font(p0.add_run("Члени комісії" if i == 0 else ""), "Times New Roman", 13)

        p1 = row.cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.line_spacing = 1.05
        p1.paragraph_format.space_after = Pt(2)
        set_run_font(p1.add_run("______________\n"), "Times New Roman", 12)
        set_run_font(p1.add_run("(підпис)"), "Times New Roman", 9)

        p2 = row.cells[2].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.line_spacing = 1.05
        p2.paragraph_format.space_after = Pt(2)
        set_run_font(p2.add_run("________________________\n"), "Times New Roman", 12)
        set_run_font(p2.add_run("(вчене звання, науковий ступінь, прізвище та ініціали)"), "Times New Roman", 9)

    tp_line("Київ – 2026 рік", size=14, space_before=24)


def add_single_table(doc, headers, rows, col_widths_cm=None, font_size=10.5, center_cols=None):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color="000000", sz="4")

    hdr_row = tbl.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for j, h_text in enumerate(headers):
        cell = hdr_row.cells[j]
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(cell, top=50, bottom=50, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        add_formatted_runs(p, h_text, font_size=font_size, base_bold=False)

    for r_vals in rows:
        row = tbl.add_row()
        set_row_cant_split(row)
        for j, val in enumerate(r_vals):
            cell = row.cells[j]
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_margins(cell, top=45, bottom=45, left=60, right=60)
            p = cell.paragraphs[0]
            if center_cols and j in center_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            add_formatted_runs(p, val, font_size=font_size, base_bold=False)
    return tbl


def add_dstu_table(doc, caption_text, table_num, headers, rows, cfg):
    """
    Вставляє таблицю за ДСТУ 3008:2015 без заливок та жирного шрифту.
    Якщо задано chunk_sizes, розбиває таблицю із написом «Продовження таблиці X.Y».
    """
    widths = cfg["widths"]
    font_size = cfg.get("font_size", 10.5)
    center_cols = cfg.get("center_cols", set())
    chunks = cfg.get("chunks")
    start_new_page = cfg.get("start_new_page", False)

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.line_spacing = 1.5
    p_cap.paragraph_format.space_before = Pt(0 if start_new_page else 8)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.first_line_indent = Cm(1.25)
    p_cap.paragraph_format.page_break_before = start_new_page
    p_cap.paragraph_format.keep_with_next = True
    add_formatted_runs(p_cap, caption_text, font_size=14, base_bold=False)

    if not chunks:
        add_single_table(doc, headers, rows, widths, font_size, center_cols)
    else:
        pos = 0
        for c_idx, sz in enumerate(chunks):
            slice_rows = rows[pos:pos + sz]
            pos += sz
            if not slice_rows:
                continue
            if c_idx > 0:
                p_cont = doc.add_paragraph()
                p_cont.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p_cont.paragraph_format.line_spacing = 1.5
                p_cont.paragraph_format.space_before = Pt(0)
                p_cont.paragraph_format.space_after = Pt(4)
                p_cont.paragraph_format.first_line_indent = Cm(1.25)
                p_cont.paragraph_format.page_break_before = True
                p_cont.paragraph_format.keep_with_next = True
                add_formatted_runs(p_cont, f"Продовження таблиці {table_num}", font_size=14, base_bold=False)
            add_single_table(doc, headers, slice_rows, widths, font_size, center_cols)


def add_landscape_figure(doc, img_path, caption_text):
    """Додає окрему альбомну сторінку з великою ER-діаграмою та прямим підписом на тій самій сторінці."""
    sec_land = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_land.orientation = WD_ORIENT.LANDSCAPE
    sec_land.page_width = Mm(297)
    sec_land.page_height = Mm(210)
    sec_land.top_margin = Mm(15)
    sec_land.bottom_margin = Mm(15)
    sec_land.left_margin = Mm(20)
    sec_land.right_margin = Mm(10)
    add_page_number_to_header(sec_land, suppress_first=False)

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(0)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(img_path, height=Cm(15.6))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.line_spacing = 1.15
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(0)
    p_cap.paragraph_format.first_line_indent = Cm(0)
    add_formatted_runs(p_cap, caption_text, font_size=13, base_bold=False, base_italic=False)

    sec_port = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_port.orientation = WD_ORIENT.PORTRAIT
    sec_port.page_width = Mm(210)
    sec_port.page_height = Mm(297)
    sec_port.top_margin = Mm(20)
    sec_port.bottom_margin = Mm(20)
    sec_port.left_margin = Mm(20)
    sec_port.right_margin = Mm(10)
    add_page_number_to_header(sec_port, suppress_first=False)


def parse_and_render_markdown(doc, md_path, img_dir, table_configs):
    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()

    i = 0
    table_idx = 0
    pending_table_caption = None
    pending_table_num = None

    while i < len(lines):
        line = lines[i].strip()
        if not line or line == "---":
            i += 1
            continue

        if line.startswith("# "):
            add_chapter_heading(doc, line[2:].strip(), page_break=True)
            i += 1
            continue

        if line.startswith("## "):
            add_sub_heading(doc, line[3:].strip())
            i += 1
            continue

        if line.startswith("### "):
            add_sub_sub_heading(doc, line[4:].strip())
            i += 1
            continue

        if line.startswith("!["):
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            img_file = os.path.join(img_dir, m.group(2)) if m else None
            i += 1
            cap_text = ""
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines) and lines[i].strip().startswith("Рисунок "):
                cap_text = lines[i].strip()
                i += 1
            if img_file:
                add_landscape_figure(doc, img_file, cap_text)
            continue

        if line.startswith("Таблиця "):
            pending_table_caption = line
            m_num = re.match(r"Таблиця\s+([\d.]+)", line)
            pending_table_num = m_num.group(1) if m_num else ""
            i += 1
            continue

        if line.startswith("|"):
            tbl_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            if len(tbl_lines) >= 3:
                headers = [c.strip() for c in tbl_lines[0].strip("|").split("|")]
                rows = []
                for tl in tbl_lines[2:]:
                    cells = [c.strip() for c in tl.strip("|").split("|")]
                    while len(cells) < len(headers):
                        cells.append("")
                    rows.append(cells[:len(headers)])
                cfg = table_configs[table_idx]
                add_dstu_table(doc, pending_table_caption, pending_table_num, headers, rows, cfg)
                pending_table_caption = None
                pending_table_num = None
                table_idx += 1
            continue

        if line.startswith("- "):
            add_body_paragraph(doc, "– " + line[2:].strip(), indent=True)
            i += 1
            continue

        if re.match(r"^\d+\.\s+", line):
            add_body_paragraph(doc, line, indent=True)
            i += 1
            continue

        para_parts = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or nxt == "---" or nxt.startswith("#") or nxt.startswith("|")
                    or nxt.startswith("- ") or nxt.startswith("![")
                    or nxt.startswith("Таблиця ") or nxt.startswith("Рисунок ")
                    or re.match(r"^\d+\.\s+", nxt)):
                break
            para_parts.append(nxt)
            i += 1
        add_body_paragraph(doc, " ".join(para_parts), indent=True)


def run_dstu_audit(docx_path: str) -> None:
    """Перевіряє безколірність, відсутність заливок, білий список bold та ДСТУ-форматування."""
    with zipfile.ZipFile(docx_path, "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")

    errors: list[str] = []
    if "<w:shd" in doc_xml:
        errors.append("Знайдено заборонену фонову заливку <w:shd> у word/document.xml")

    bad_colors = [
        c for c in re.findall(r'<w:color\s+w:val="([^"]+)"', doc_xml)
        if c.lower() not in ("000000", "auto")
    ]
    if bad_colors:
        errors.append(f"Знайдено нечорні кольори тексту в document.xml: {sorted(set(bad_colors))}")

    doc = Document(docx_path)
    allowed_bold_texts = {"КУРСОВА РОБОТА"}

    for p in doc.paragraphs:
        txt = p.text
        for bad_tok, label in (("`", "`"), ("**", "**"), ("—", "—")):
            if bad_tok in txt:
                errors.append(f"Знайдено {label} у параграфі: {txt[:80]}")
        if txt.lstrip().startswith("##"):
            errors.append(f"Знайдено markdown-заголовок: {txt[:80]}")
        is_heading = p.style.name in ("Heading 1", "Heading 2", "Heading 3")
        if not is_heading and txt.strip() not in allowed_bold_texts:
            if any(r.bold for r in p.runs):
                errors.append(f"Заборонений bold у параграфі: {txt[:80]}")

    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                ctxt = cell.text
                for bad_tok, label in (("`", "`"), ("**", "**"), ("—", "—")):
                    if bad_tok in ctxt:
                        errors.append(f"Знайдено {label} у таблиці: {ctxt[:80]}")
                for p in cell.paragraphs:
                    if any(r.bold for r in p.runs):
                        errors.append(f"Заборонений bold у комірці таблиці: {ctxt[:80]}")

    if errors:
        raise AssertionError("Аудит ДСТУ провалено:\n" + "\n".join("  - " + e for e in errors[:20]))
    print(f"DSTU Part1 audit PASSED: {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables, 0 <w:shd>, 0 non-black, 0 forbidden bold.")


def main():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    docs_dir = os.path.join(root_dir, "docs")
    out_path = os.path.join(docs_dir, "coursework_part1.docx")

    doc = Document()
    configure_dstu_styles(doc)

    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(20)
    section.left_margin = Mm(20)
    section.right_margin = Mm(10)
    add_page_number_to_header(section, suppress_first=True)

    # 1. Титульний аркуш
    add_title_page(doc)

    # 2. Розділ 1.1 Опис предметного середовища
    parse_and_render_markdown(
        doc,
        os.path.join(docs_dir, "02_domain_description.md"),
        docs_dir,
        table_configs={
            0: {
                "widths": [3.3, 4.2, 3.5, 7.0],
                "font_size": 10.5,
                "chunks": [8, 6],
                "start_new_page": False,
            },
        },
    )

    # 3. Розділ 3 Побудова ER-моделі
    parse_and_render_markdown(
        doc,
        os.path.join(docs_dir, "03_er_model_section.md"),
        docs_dir,
        table_configs={
            0: {
                "widths": [1.0, 3.6, 5.9, 7.5],
                "font_size": 10.5,
                "center_cols": {0},
                "chunks": [8, 8, 8],
                "start_new_page": False,
            },
            1: {
                "widths": [0.9, 5.5, 2.0, 2.2, 7.4],
                "font_size": 10.0,
                "center_cols": {0, 2, 3},
                "chunks": [10, 10, 10],
                "start_new_page": False,
            },
            2: {
                "widths": [5.4, 2.0, 3.0, 2.6, 2.5, 2.5],
                "font_size": 9.5,
                "center_cols": {1, 2, 3, 4, 5},
                "chunks": None,
                "start_new_page": False,
            },
        },
    )

    doc.save(out_path)
    print(f"Successfully generated: {out_path}")
    run_dstu_audit(out_path)


if __name__ == "__main__":
    main()
