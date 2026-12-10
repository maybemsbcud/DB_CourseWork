#!/usr/bin/env python3
"""
Генератор фінального Word-документа (coursework/coursework_part1.docx)
за ДСТУ 3008:2015 та методичкою КПІ (усі зауваження аудиту виправлено):
- Титульний аркуш (1 сторінка, без перенесення ліній підкреслення)
- Розділ 1.1 Опис предметного середовища (прямий шрифт без зайвого жирного, єдине тире –, Таблиця 1.1 з «Продовження таблиці 1.1»)
- Розділ 3 Побудова ER-моделі (Таблиці 3.1 і 3.2 з «Продовження таблиці», без розриву слів; Рисунок 3.1 на альбомній сторінці з прямим підписом на тій самій сторінці; Таблиця 3.3 без розриву слів)
"""

import os
import re
from docx import Document
from docx.shared import Pt, Cm, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls


def set_cell_shading(cell, fill_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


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
        f'</w:tblBorders>'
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
        f'</w:tblBorders>'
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
        run.font.name = "Times New Roman"
        run.font.size = Pt(14)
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
    """Парсить **bold** (для ключів PK/FK у табл. 3.1) та гарантовано видаляє всі зворотні апострофи `."""
    clean_text = text.replace("`", "")
    token_re = re.compile(r"(\*\*[^*]+\*\*)")
    parts = token_re.split(clean_text)
    for part in parts:
        if not part:
            continue
        bold = base_bold
        content = part
        if part.startswith("**") and part.endswith("**"):
            bold = True
            content = part[2:-2]
        r = p.add_run(content)
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        r.bold = bold
        r.italic = base_italic
        r.font.color.rgb = RGBColor(0, 0, 0)


def add_body_paragraph(doc, text, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=0, space_before=0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(1.25) if indent else Cm(0)
    add_formatted_runs(p, text, font_size=14)
    return p


def add_chapter_heading(doc, text, page_break=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(12)
    pf.first_line_indent = Cm(0)
    pf.page_break_before = page_break
    pf.keep_with_next = True
    r = p.add_run(text.upper())
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p


def add_sub_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.first_line_indent = Cm(1.25)
    pf.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p


def add_sub_sub_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(8)
    pf.space_after = Pt(4)
    pf.first_line_indent = Cm(1.25)
    pf.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(14)
    r.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p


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
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        r.underline = underline
        r.font.color.rgb = RGBColor(0, 0, 0)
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
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(14)
    r2 = p_disc.add_run("«Бази даних»")
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(14)
    r2.underline = True
    tp_line("(назва дисципліни)", size=10, space_after=12)

    p_topic = doc.add_paragraph()
    p_topic.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_topic.paragraph_format.line_spacing = 1.2
    p_topic.paragraph_format.space_after = Pt(18)
    r_lbl = p_topic.add_run("на тему: ")
    r_lbl.font.name = "Times New Roman"
    r_lbl.font.size = Pt(14)
    r_val = p_topic.add_run("База даних наземного обслуговування повітряних суден в аеропорту")
    r_val.font.name = "Times New Roman"
    r_val.font.size = Pt(14)
    r_val.bold = True
    r_val.underline = True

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
            r.font.name = "Times New Roman"
            r.font.size = Pt(sz)
            r.underline = u
            r.bold = b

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
        r0 = p0.add_run("Члени комісії" if i == 0 else "")
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(13)

        p1 = row.cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.line_spacing = 1.05
        p1.paragraph_format.space_after = Pt(2)
        r1a = p1.add_run("______________\n")
        r1a.font.name = "Times New Roman"
        r1a.font.size = Pt(12)
        r1b = p1.add_run("(підпис)")
        r1b.font.name = "Times New Roman"
        r1b.font.size = Pt(9)

        p2 = row.cells[2].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.line_spacing = 1.05
        p2.paragraph_format.space_after = Pt(2)
        r2a = p2.add_run("________________________\n")
        r2a.font.name = "Times New Roman"
        r2a.font.size = Pt(12)
        r2b = p2.add_run("(вчене звання, науковий ступінь, прізвище та ініціали)")
        r2b.font.name = "Times New Roman"
        r2b.font.size = Pt(9)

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
        set_cell_shading(cell, "E8EEF5")
        set_cell_margins(cell, top=50, bottom=50, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        add_formatted_runs(p, h_text, font_size=font_size, base_bold=True)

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
            add_formatted_runs(p, val, font_size=font_size)
    return tbl


def add_dstu_table(doc, caption_text, table_num, headers, rows, cfg):
    """
    Вставляє таблицю за ДСТУ 3008:2015.
    Якщо задано chunk_sizes, розбиває таблицю по сторінках із написом «Продовження таблиці X.Y»!
    """
    widths = cfg["widths"]
    font_size = cfg.get("font_size", 10.5)
    center_cols = cfg.get("center_cols", set())
    chunks = cfg.get("chunks")
    start_new_page = cfg.get("start_new_page", False)

    # Перший підпис таблиці
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.line_spacing = 1.5
    p_cap.paragraph_format.space_before = Pt(0 if start_new_page else 8)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.first_line_indent = Cm(1.25)
    p_cap.paragraph_format.page_break_before = start_new_page
    p_cap.paragraph_format.keep_with_next = True
    add_formatted_runs(p_cap, caption_text, font_size=14)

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
                add_formatted_runs(p_cont, f"Продовження таблиці {table_num}", font_size=14)
            add_single_table(doc, headers, slice_rows, widths, font_size, center_cols)

    p_after = doc.add_paragraph()
    p_after.paragraph_format.space_before = Pt(0)
    p_after.paragraph_format.space_after = Pt(6)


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
    # Висота 15.6 см ідеально вміщує діаграму (1720x1700 -> ~15.8 см шириною) + підпис на 1 альбомній сторінці!
    run.add_picture(img_path, height=Cm(15.6))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.line_spacing = 1.15
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(0)
    p_cap.paragraph_format.first_line_indent = Cm(0)
    # За ДСТУ 3008:2015 підпис рисунка прямим шрифтом (не курсивом!), по центру, без крапки в кінці
    add_formatted_runs(p_cap, caption_text, font_size=13, base_italic=False)

    # Повертаємо книжкову орієнтацію для наступного підрозділу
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

        # Зображення + наступний рядок підпису -> на альбомну сторінку
        if line.startswith("!["):
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            img_file = os.path.join(img_dir, m.group(2)) if m else None
            i += 1
            # Шукаємо підпис Рисунок ...
            cap_text = ""
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines) and lines[i].strip().startswith("Рисунок "):
                cap_text = lines[i].strip()
                i += 1
            if img_file:
                add_landscape_figure(doc, img_file, cap_text)
            continue

        # Підпис таблиці (Таблиця X.Y – ...)
        if line.startswith("Таблиця "):
            pending_table_caption = line
            m_num = re.match(r"Таблиця\s+([\d.]+)", line)
            pending_table_num = m_num.group(1) if m_num else ""
            i += 1
            continue

        # Markdown-таблиця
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


def main():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    docs_dir = os.path.join(root_dir, "docs")
    out_path = os.path.join(docs_dir, "coursework_part1.docx")

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)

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
                "start_new_page": True,
            },
        },
    )

    # 3. Розділ 3 Побудова ER-моделі
    parse_and_render_markdown(
        doc,
        os.path.join(docs_dir, "03_er_model_section.md"),
        docs_dir,
        table_configs={
            # Таблиця 3.1 (24 сутності -> 8 + 8 + 8 з «Продовження таблиці 3.1»)
            0: {
                "widths": [1.0, 3.6, 5.9, 7.5],
                "font_size": 10.5,
                "center_cols": {0},
                "chunks": [8, 8, 8],
                "start_new_page": True,
            },
            # Таблиця 3.2 (30 зв'язків -> 10 + 10 + 10 з «Продовження таблиці 3.2», колонка Зв'язок 5.5 см)
            1: {
                "widths": [0.9, 5.5, 2.0, 2.2, 7.4],
                "font_size": 10.0,
                "center_cols": {0, 2, 3},
                "chunks": [10, 10, 10],
                "start_new_page": True,
            },
            # Таблиця 3.3 (15 рядків, шрифт 9.5 pt, жодне слово не рветься!)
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


if __name__ == "__main__":
    main()
