#!/usr/bin/env python3
"""
Генератор повної пояснювальної записки (docs/coursework_full.docx) за ДСТУ 3008:2015,
ДСТУ 8302:2015 та методичними вказівками КПІ (2023) — сувора безколірність, без заливок та зайвого жирного.
Не змінює scripts/build_docx.py та docs/coursework_part1.docx.
Включає:
- Титульний аркуш (Додаток А) + Лист завдання з календарним планом (Додаток Б, Секція 1 без нумерації)
- Секція 2 з наскрізною нумерацією (PAGE зверху справа): ЗМІСТ (Word TOC), ВСТУП, Розділи 1–7,
  ВИСНОВКИ, СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ, ДОДАТОК А, ДОДАТОК Б, ДОДАТОК В
- Компактний Додаток Б (зведені таблиці Б.1/Б.2 + слоти під скриншоти)
- Автоматичний пост-генераційний аудит ДСТУ 3008:2015 (0 <w:shd>, 0 кольорів, 0 забороненого bold, БП-19)
"""

from __future__ import annotations

import json
import os
import re
import struct
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Mm, Pt, RGBColor


# ---------------------------------------------------------------------------
# Допоміжні XML-функції форматування Word (строго безколірні, 0 <w:shd>)
# ---------------------------------------------------------------------------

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


def set_cell_margins(cell, top: int = 45, bottom: int = 45, left: int = 75, right: int = 75) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color: str = "000000", sz: str = "4") -> None:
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


def remove_table_borders(table) -> None:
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


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def set_row_min_height(row, height_cm: float) -> None:
    trPr = row._tr.get_or_add_trPr()
    trHeight = OxmlElement("w:trHeight")
    trHeight.set(qn("w:val"), str(int(round(height_cm * 567.0))))
    trHeight.set(qn("w:hRule"), "atLeast")
    trPr.append(trHeight)


def set_code_left_border(p) -> None:
    """Тонка чорна ліва лінія для блоку коду (без заливки та кольорів)."""
    pPr = p._p.get_or_add_pPr()
    pPr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="4" w:space="6" w:color="000000"/>'
            f"</w:pBdr>"
        )
    )


def enable_auto_update_fields(doc: Document) -> None:
    """Додає <w:updateFields w:val='true'/> у word/settings.xml для автооновлення ЗМІСТУ."""
    settings_el = doc.settings.element
    if settings_el.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings_el.append(uf)


def add_page_number_to_header(section, show_number: bool = True) -> None:
    """Налаштовує верхній колонтитул: порожній у Секції 1, PAGE справа у Секції 2+."""
    section.different_first_page_header_footer = False
    header = section.header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if not show_number:
        return

    for fld_type, instr in (("begin", None), (None, "PAGE"), ("separate", None), ("end", None)):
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


def configure_dstu_styles(doc: Document) -> None:
    """Налаштовує стилі Normal, Heading 1, Heading 2, Heading 3 за ДСТУ 3008:2015 (строго чорні)."""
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


def sanitize_prose(text: str) -> str:
    """Прибирає ` та ** і замінює довге тире — на середнє –."""
    return text.replace("`", "").replace("**", "").replace("—", "–")


def add_formatted_runs(p, text: str, font_size: float = 14.0,
                       base_bold: bool = False, base_italic: bool = False) -> None:
    """Додає текст без напівжирного у прозі/таблицях та без ` / ** / —."""
    clean_text = sanitize_prose(text)
    if not clean_text:
        return
    r = p.add_run(clean_text)
    set_run_font(r, "Times New Roman", font_size, bold=base_bold, italic=base_italic)


def add_body_paragraph(doc: Document, text: str, indent: bool = True,
                       align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
                       space_after: float = 0, space_before: float = 0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(1.25) if indent else Cm(0)
    add_formatted_runs(p, text, font_size=14.0, base_bold=False)
    return p


def add_chapter_heading(doc: Document, text: str, page_break: bool = True):
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(12)
    pf.first_line_indent = Cm(0)
    pf.page_break_before = page_break
    pf.keep_with_next = True
    r = p.add_run(sanitize_prose(text).upper())
    set_run_font(r, "Times New Roman", 14.0, bold=True)
    return p


def add_sub_heading(doc: Document, text: str):
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.first_line_indent = Cm(1.25)
    pf.keep_with_next = True
    r = p.add_run(sanitize_prose(text))
    set_run_font(r, "Times New Roman", 14.0, bold=True)
    return p


def add_sub_sub_heading(doc: Document, text: str):
    p = doc.add_paragraph(style="Heading 3")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(8)
    pf.space_after = Pt(4)
    pf.first_line_indent = Cm(1.25)
    pf.keep_with_next = True
    r = p.add_run(sanitize_prose(text))
    set_run_font(r, "Times New Roman", 14.0, bold=True)
    return p


def add_code_block(doc: Document, code_lines: list[str], font_size: float = 9.5,
                   line_spacing: float = 1.0, left_indent_cm: float = 1.25) -> None:
    """Рендерить блок коду чисто чорним Courier New без фонової заливки та бектиків."""
    cleaned_lines = [ln.replace("—", "–") for ln in code_lines]
    text = "\n".join(cleaned_lines).rstrip("\n")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = line_spacing
    pf.space_before = Pt(3)
    pf.space_after = Pt(5)
    pf.first_line_indent = Cm(0)
    pf.left_indent = Cm(left_indent_cm)
    pf.right_indent = Cm(0.2)
    set_code_left_border(p)
    r = p.add_run(text)
    set_run_font(r, "Courier New", font_size, bold=False)


# ---------------------------------------------------------------------------
# Титульний аркуш (Додаток А), Лист завдання (Додаток Б), ЗМІСТ (TOC)
# ---------------------------------------------------------------------------

def add_title_page(doc: Document) -> None:
    """Титульний аркуш за Додатком А методички КПІ (1 сторінка, без нумерації)."""
    def tp_line(text: str, size: float = 14.0, bold: bool = False,
                align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.CENTER,
                space_before: float = 0, space_after: float = 0, underline: bool = False):
        p = doc.add_paragraph()
        p.alignment = align
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.first_line_indent = Cm(0)
        r = p.add_run(text)
        set_run_font(r, "Times New Roman", size, bold=bold, underline=underline)
        return p

    tp_line("НАЦІОНАЛЬНИЙ ТЕХНІЧНИЙ УНІВЕРСИТЕТ УКРАЇНИ", 14)
    tp_line("«КИЇВСЬКИЙ ПОЛІТЕХНІЧНИЙ ІНСТИТУТ", 14)
    tp_line("ІМЕНІ ІГОРЯ СІКОРСЬКОГО»", 14, space_after=6)

    tp_line("ФАКУЛЬТЕТ ІНФОРМАТИКИ ТА ОБЧИСЛЮВАЛЬНОЇ ТЕХНІКИ", 14, underline=True)
    tp_line("(повна назва інституту/факультету)", 10, space_after=6)

    tp_line("КАФЕДРА інформатики та програмної інженерії", 14, underline=True)
    tp_line("(повна назва кафедри)", 10, space_after=22)

    tp_line("КУРСОВА РОБОТА", 16, bold=True, space_after=4)
    p_disc = doc.add_paragraph()
    p_disc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_disc.paragraph_format.line_spacing = 1.1
    p_disc.paragraph_format.space_after = Pt(0)
    set_run_font(p_disc.add_run("з дисципліни "), "Times New Roman", 14)
    set_run_font(p_disc.add_run("«Бази даних»"), "Times New Roman", 14, underline=True)
    tp_line("(назва дисципліни)", 10, space_after=12)

    p_topic = doc.add_paragraph()
    p_topic.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_topic.paragraph_format.line_spacing = 1.2
    p_topic.paragraph_format.space_after = Pt(18)
    set_run_font(p_topic.add_run("на тему: "), "Times New Roman", 14)
    set_run_font(
        p_topic.add_run("База даних наземного обслуговування повітряних суден в аеропорту"),
        "Times New Roman", 14, bold=False, underline=True,
    )

    t_info = doc.add_table(rows=1, cols=2)
    t_info.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(t_info)
    t_info.autofit = False
    t_info.columns[0].width = Cm(8.0)
    t_info.columns[1].width = Cm(10.0)
    c_right = t_info.cell(0, 1)
    c_right.paragraphs[0].text = ""

    def add_right_line(parts, space_after=2):
        p = c_right.add_paragraph() if (c_right.paragraphs[0].text or len(c_right.paragraphs[0].runs)) else c_right.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        for txt, sz, u, _ in parts:
            set_run_font(p.add_run(txt), "Times New Roman", sz, bold=False, underline=u)

    add_right_line([("Студента ", 13, False, False), (" 2 ", 13, True, False), (" курсу ", 13, False, False), (" ІП-56 ", 13, True, False), (" групи", 13, False, False)])
    add_right_line([("спеціальності ", 13, False, False), ("121 «Інженерія програмного забезпечення»", 13, True, False)])
    add_right_line([("Левченка Данила ____________", 13, True, False)], space_after=0)
    add_right_line([("              (прізвище та ініціали)", 9, False, False)], space_after=6)
    add_right_line([("Керівник _______________________", 13, False, False)], space_after=0)
    add_right_line([("_______________________________", 13, False, False)], space_after=0)
    add_right_line([("(посада, вчене звання, науковий ступінь, прізвище та ініціали)", 9, False, False)], space_after=6)
    add_right_line([("Національна шкала _______________", 13, False, False)], space_after=2)
    add_right_line([("Кількість балів: _____ Оцінка ECTS ____", 13, False, False)], space_after=4)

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

    tp_line("Київ – 2026 рік", 14, space_before=24)


def add_task_sheet(doc: Document) -> None:
    """Лист завдання на курсову роботу за Додатком Б методички КПІ (2 сторінки у Секції 1)."""
    def ts_line(text: str, size: float = 12.0, bold: bool = False,
                align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
                space_before: float = 0, space_after: float = 2,
                indent_cm: float = 0.0, page_break: bool = False):
        p = doc.add_paragraph()
        p.alignment = align
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.first_line_indent = Cm(indent_cm)
        pf.page_break_before = page_break
        r = p.add_run(text)
        set_run_font(r, "Times New Roman", size, bold=bold)
        return p

    ts_line("Національний технічний університет України", 12, align=WD_ALIGN_PARAGRAPH.CENTER, page_break=True, space_after=1)
    ts_line("«Київський політехнічний інститут імені Ігоря Сікорського»", 12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    ts_line("Факультет Інформатики та обчислювальної техніки", 12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=1)
    ts_line("Кафедра Інформатики та програмної інженерії", 12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=1)
    ts_line("Дисципліна Бази даних", 12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=1)
    ts_line("Курс 2   Група ІП-56   Семестр 3", 12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=10)

    ts_line("ЗАВДАННЯ", 13.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=1)
    ts_line("НА КУРСОВУ РОБОТУ СТУДЕНТУ", 13.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)

    ts_line("Левченку Данилу ____________________", 12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)
    ts_line("1. Тема роботи: База даних наземного обслуговування повітряних суден в аеропорту.", 12, space_after=3)
    ts_line("керівник роботи _________________________________________________", 12, space_after=6)
    ts_line("2. Строк подання студентом роботи: «____» грудня 2026 р.", 12, space_after=4)
    ts_line("3. Вихідні дані до роботи: галузеві стандарти IATA AHM, IATA SGHA, ICAO Annex 14; СКБД PostgreSQL 16 (Docker); вимоги ДСТУ 3008:2015 та методичні вказівки КПІ.", 12, space_after=4)
    ts_line("4. Зміст розрахунково-пояснювальної записки (перелік питань, які потрібно розробити):", 12, bold=False, space_after=2)
    questions = [
        "– аналіз предметного середовища наземного обслуговування ПС та порівняння існуючих аналогів;",
        "– формулювання 19 бізнес-правил, побудова концептуальної ER-моделі (24 сутності, 30 зв’язків);",
        "– перетворення ER-моделі у реляційну схему 3НФ та створення фізичної БД у PostgreSQL 16;",
        "– налаштування 5-рольової моделі безпеки (db_admin, handling_dispatcher, ramp_supervisor, billing_manager, analytics_viewer);",
        "– детермінована генерація та імпорт узгодженого датасету (126 534 рядки);",
        "– реалізація 10 тригерів (9 рядкових та 1 операторний), 6 функцій, 5 процедур, 4 представлень, 22 аналітичних запитів і 9 індексів оптимізації;",
        "– автоматизоване інтеграційне тестування та оцінка ефективності оптимізації.",
    ]
    for q in questions:
        ts_line(q, 11.5, indent_cm=0.6, space_after=1.5)

    ts_line("5. Перелік графічного матеріалу (з точним зазначенням обов’язкових креслень): Рисунок 3.1 – Концептуальна ER-модель предметної області (Crow’s Foot); Рисунок 5.1 – Фізична схема бази даних у PostgreSQL 16; Рисунки Б.1–Б.6 – результати виконання запитів, програмних об’єктів та планів EXPLAIN (ANALYZE, BUFFERS).", 12, space_before=4, space_after=4)
    ts_line("6. Дата видачі завдання: «01» жовтня 2026 р.", 12, space_after=6)

    ts_line("КАЛЕНДАРНИЙ ПЛАН", 13, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6, page_break=True)
    cal_headers = ["№ з/п", "Найменування етапу курсової роботи", "Термін виконання", "Примітка"]
    cal_rows = [
        ["1", "Аналіз предметного середовища та огляд існуючих систем", "01.10 – 12.10.2026", "Виконано"],
        ["2", "Формулювання бізнес-правил та побудова ER-моделі", "13.10 – 25.10.2026", "Виконано"],
        ["3", "Проєктування реляційної схеми 3НФ та DDL-скрипта (PostgreSQL 16)", "26.10 – 08.11.2026", "Виконано"],
        ["4", "Розробка матриці ролей і політик доступу (GRANT/REVOKE)", "09.11 – 16.11.2026", "Виконано"],
        ["5", "Генерація та імпорт тестових даних (126 534 рядки)", "17.11 – 24.11.2026", "Виконано"],
        ["6", "Реалізація тригерів, збережених функцій, процедур і представлень", "25.11 – 02.12.2026", "Виконано"],
        ["7", "Розробка 22 аналітичних запитів, індексної оптимізації та тестів", "03.12 – 08.12.2026", "Виконано"],
        ["8", "Оформлення пояснювальної записки та підготовка до захисту", "09.12 – 11.12.2026", "Виконано"],
    ]
    add_single_table(doc, cal_headers, cal_rows, [1.4, 9.8, 4.0, 2.8], font_size=11.0, center_cols={0, 2, 3}, cell_pad_v=45)

    p_sig = doc.add_paragraph()
    p_sig.paragraph_format.space_before = Pt(24)
    p_sig.paragraph_format.line_spacing = 1.4
    p_sig.paragraph_format.first_line_indent = Cm(0)
    r_sig = p_sig.add_run(
        "Студент ________________________  Левченко Данило\n"
        "Керівник роботи ________________  ________________________"
    )
    set_run_font(r_sig, "Times New Roman", 12.5)


def add_toc_page(doc: Document) -> None:
    """Додає сторінку ЗМІСТ із динамічним полем Word TOC та структурованим переліком розділів."""
    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_hdr.paragraph_format.line_spacing = 1.5
    p_hdr.paragraph_format.space_before = Pt(0)
    p_hdr.paragraph_format.space_after = Pt(10)
    p_hdr.paragraph_format.first_line_indent = Cm(0)
    p_hdr.paragraph_format.keep_with_next = True
    r_hdr = p_hdr.add_run("ЗМІСТ")
    set_run_font(r_hdr, "Times New Roman", 14.0, bold=True)

    p_toc = doc.add_paragraph()
    p_toc.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_toc.paragraph_format.line_spacing = 1.25
    p_toc.paragraph_format.first_line_indent = Cm(0)

    fld_specs = [
        ("begin", None),
        (None, 'TOC \\o "1-2" \\h \\z \\u'),
        ("separate", None),
    ]
    for ftype, instr in fld_specs:
        run = p_toc.add_run()
        set_run_font(run, "Times New Roman", 14.0)
        if ftype:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), ftype)
            if ftype == "begin":
                fc.set(qn("w:dirty"), "true")
            run._r.append(fc)
        if instr:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = instr
            run._r.append(it)

    toc_lines = [
        "ВСТУП",
        "1 АНАЛІЗ ОБ’ЄКТУ ДОСЛІДЖЕННЯ",
        "    1.1 Опис предметного середовища",
        "    1.2 Аналіз існуючих програмних продуктів",
        "2 ПОСТАНОВКА ЗАВДАННЯ",
        "3 ПОБУДОВА ER-МОДЕЛІ",
        "    3.1 Бізнес-правила",
        "    3.2 Вибір сутностей",
        "    3.3 Набори атрибутів сутностей та зв’язки між ними",
        "    3.4 Графічне подання ER-моделі",
        "    3.5 Модель користувачів бази даних",
        "4 РЕЛЯЦІЙНА МОДЕЛЬ БАЗИ ДАНИХ",
        "    4.1 Обґрунтування вибору СКБД PostgreSQL та правила іменування",
        "    4.2 Характеристика відношень бази даних",
        "    4.3 Опис обмежень цілісності, генераторів та політик видалення",
        "    4.4 Доведення відповідності третій нормальній формі (3НФ)",
        "5 РЕАЛІЗАЦІЯ БАЗИ ДАНИХ",
        "    5.1 Створення бази даних у форматі СКБД PostgreSQL",
        "    5.2 Імпортування даних у таблиці бази даних",
        "6 СТВОРЕННЯ КОРИСТУВАЧІВ БАЗИ ДАНИХ",
        "    6.1 Роль db_admin (Адміністратор бази даних)",
        "    6.2 Роль handling_dispatcher (Диспетчер наземного обслуговування)",
        "    6.3 Роль ramp_supervisor (Бригадир перону / Інженер GSE)",
        "    6.4 Роль billing_manager (Менеджер з білінгу)",
        "    6.5 Роль analytics_viewer (Аналітик / Аудитор)",
        "7 РОБОТА З БАЗОЮ ДАНИХ",
        "    7.1 SQL-запити",
        "    7.2 Функції та збережені процедури",
        "    7.3 Тригери",
        "    7.4 Представлення та матеріалізоване представлення",
        "    7.5 Індекси та оптимізація виконання запитів",
        "    7.6 Тестування працездатності бази даних",
        "ВИСНОВКИ",
        "СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ",
        "ДОДАТОК А Повні лістинги SQL-скриптів бази даних",
        "ДОДАТОК Б Результати виконання запитів, програмних об’єктів та оптимізації продуктивності",
        "ДОДАТОК В Зразок файлу імпортованих даних (flight_turnaround, 50 рядків)",
    ]
    r_toc = p_toc.add_run("\n".join(toc_lines))
    set_run_font(r_toc, "Times New Roman", 12.5, bold=False, italic=False)

    run_end = p_toc.add_run()
    set_run_font(run_end, "Times New Roman", 14.0)
    fc_end = OxmlElement("w:fldChar")
    fc_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fc_end)


# ---------------------------------------------------------------------------
# Таблиці, слоти під скриншоти та рисунки ДСТУ 3008:2015
# ---------------------------------------------------------------------------

def add_single_table(doc: Document, headers: list[str], rows: list[list[str]],
                     col_widths_cm: list[float] | None = None,
                     font_size: float = 10.5,
                     center_cols: set[int] | None = None,
                     cell_pad_v: int = 40,
                     line_spacing: float = 1.05):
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
        set_cell_margins(cell, top=cell_pad_v, bottom=cell_pad_v, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = line_spacing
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
            set_cell_margins(cell, top=cell_pad_v, bottom=cell_pad_v, left=60, right=60)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (center_cols and j in center_cols) else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = line_spacing
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            add_formatted_runs(p, val, font_size=font_size, base_bold=False)
    return tbl


def compute_auto_widths(headers: list[str], rows: list[list[str]], total_cm: float = 18.0) -> list[float]:
    """Автоматично підбирає ширини колонок на повну ширину поля (18.0 см)."""
    ncols = len(headers)
    if ncols == 0:
        return []
    weights: list[float] = []
    for j in range(ncols):
        max_len = len(sanitize_prose(headers[j]))
        for r in rows[:25]:
            if j < len(r):
                max_len = max(max_len, len(sanitize_prose(r[j])))
        weights.append(max(4.0, min(42.0, float(max_len))))
    s = sum(weights)
    widths = [round(total_cm * w / s, 2) for w in weights]
    widths[-1] = round(total_cm - sum(widths[:-1]), 2)
    return widths


def resolve_table_config(table_num: str | None, headers: list[str], rows: list[list[str]]) -> dict[str, object]:
    """Повертає конфігурацію таблиці за її номером або автоналаштуванням (з вирівнюванням чанків по сторінках)."""
    if table_num == "1.1":
        return {"widths": [3.3, 4.2, 3.5, 7.0], "font_size": 10.0, "chunks": [8, 6], "start_new_page": True}
    if table_num == "3.1":
        return {"widths": [1.0, 3.6, 5.9, 7.5], "font_size": 10.0, "center_cols": {0}, "chunks": [8, 8, 8], "start_new_page": True}
    if table_num == "3.2":
        return {"widths": [0.9, 5.5, 2.0, 2.2, 7.4], "font_size": 9.5, "center_cols": {0, 2, 3}, "chunks": [10, 10, 10], "start_new_page": True}
    if table_num == "3.3":
        return {"widths": [5.4, 2.0, 3.0, 2.6, 2.5, 2.5], "font_size": 9.5, "center_cols": {1, 2, 3, 4, 5}, "chunks": None, "start_new_page": False}
    if table_num == "4.1":
        return {"widths": [0.9, 3.2, 3.0, 3.3, 2.4, 5.2], "font_size": 9.5, "center_cols": {0}, "chunks": [12, 12], "start_new_page": True}
    if table_num and re.match(r"^4\.([2-9]|1\d|2[0-5])$", table_num):
        return {
            "widths": [3.3, 2.2, 1.7, 2.2, 8.6],
            "font_size": 9.0,
            "center_cols": {2},
            "chunks": None,
            "start_new_page": False,
            "cell_pad_v": 18,
            "line_spacing": 1.0,
        }
    if table_num == "4.26":
        return {"widths": [1.6, 8.2, 8.2], "font_size": 9.5, "center_cols": {0}, "chunks": [10, 9], "start_new_page": True}
    if table_num == "5.1":
        return {"widths": [1.0, 4.5, 9.5, 3.0], "font_size": 9.5, "center_cols": {0, 3}, "chunks": [13, 12], "start_new_page": True}

    widths = compute_auto_widths(headers, rows, total_cm=18.0)
    font_sz = 9.0 if len(headers) >= 7 else 9.5
    chunks = None
    if table_num and len(rows) > 18:
        chunks = [16] * ((len(rows) + 15) // 16)
    return {
        "widths": widths,
        "font_size": font_sz,
        "center_cols": set(),
        "chunks": chunks,
        "start_new_page": False,
        "cell_pad_v": 30,
        "line_spacing": 1.0,
    }


def add_dstu_table(doc: Document, caption_text: str | None, table_num: str | None,
                   headers: list[str], rows: list[list[str]], cfg: dict[str, object]) -> None:
    """Вставляє таблицю за ДСТУ 3008:2015 без зайвих порожніх абзаців після таблиці."""
    widths: list[float] = cfg.get("widths") or []  # type: ignore[assignment]
    center_cols: set[int] = cfg.get("center_cols", set())  # type: ignore[assignment]
    if len(widths) != len(headers):
        widths = compute_auto_widths(headers, rows, total_cm=18.0)
        center_cols = {c for c in center_cols if c < len(headers)}
    font_size = float(cfg.get("font_size", 9.5))  # type: ignore[arg-type]
    chunks: list[int] | None = cfg.get("chunks")  # type: ignore[assignment]
    start_new_page = bool(cfg.get("start_new_page", False))
    cell_pad_v = int(cfg.get("cell_pad_v", 35))  # type: ignore[arg-type]
    line_spacing = float(cfg.get("line_spacing", 1.0))  # type: ignore[arg-type]

    if caption_text:
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_cap.paragraph_format.line_spacing = 1.5
        p_cap.paragraph_format.space_before = Pt(0 if start_new_page else 6)
        p_cap.paragraph_format.space_after = Pt(3)
        p_cap.paragraph_format.first_line_indent = Cm(1.25)
        p_cap.paragraph_format.page_break_before = start_new_page
        p_cap.paragraph_format.keep_with_next = True
        add_formatted_runs(p_cap, caption_text, font_size=14.0, base_bold=False)

    if not chunks:
        add_single_table(doc, headers, rows, widths, font_size, center_cols, cell_pad_v, line_spacing)
    else:
        pos = 0
        for c_idx, sz in enumerate(chunks):
            slice_rows = rows[pos:pos + sz]
            pos += sz
            if not slice_rows:
                continue
            if c_idx > 0 and table_num:
                p_cont = doc.add_paragraph()
                p_cont.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p_cont.paragraph_format.line_spacing = 1.5
                p_cont.paragraph_format.space_before = Pt(0)
                p_cont.paragraph_format.space_after = Pt(3)
                p_cont.paragraph_format.first_line_indent = Cm(1.25)
                p_cont.paragraph_format.page_break_before = True
                p_cont.paragraph_format.keep_with_next = True
                add_formatted_runs(p_cont, f"Продовження таблиці {table_num}", font_size=14.0, base_bold=False)
            add_single_table(doc, headers, slice_rows, widths, font_size, center_cols, cell_pad_v, line_spacing)


def add_screenshot_placeholder(doc: Document, caption_text: str, placeholder_hint: str) -> None:
    """Додає чисту безколірну рамку-слот для скриншота (18.0 x 4.5 см) із прямим підписом."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color="000000", sz="4")
    row = tbl.rows[0]
    set_row_cant_split(row)
    set_row_min_height(row, 4.5)
    cell = row.cells[0]
    cell.width = Cm(18.0)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    set_run_font(p.add_run(placeholder_hint), "Times New Roman", 12.0, bold=False, italic=False)

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.line_spacing = 1.15
    p_cap.paragraph_format.space_before = Pt(3)
    p_cap.paragraph_format.space_after = Pt(8)
    p_cap.paragraph_format.first_line_indent = Cm(0)
    add_formatted_runs(p_cap, caption_text.rstrip("."), font_size=13.0, base_bold=False, base_italic=False)


def read_png_size(path: Path) -> tuple[int, int]:
    """Читає фактичні розміри PNG із заголовка IHDR."""
    with path.open("rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Некоректний PNG: {path}")
    return struct.unpack(">II", header[16:24])


def add_landscape_figure(doc: Document, img_path: Path, caption_text: str) -> None:
    """Додає окрему альбомну сторінку з пропорційним масштабуванням діаграми за IHDR."""
    sec_land = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_land.orientation = WD_ORIENT.LANDSCAPE
    sec_land.page_width = Mm(297)
    sec_land.page_height = Mm(210)
    sec_land.top_margin = Mm(15)
    sec_land.bottom_margin = Mm(15)
    sec_land.left_margin = Mm(20)
    sec_land.right_margin = Mm(10)
    add_page_number_to_header(sec_land, show_number=True)

    w_px, h_px = read_png_size(img_path)
    scale = min(26.0 / w_px, 15.6 / h_px)
    w_cm = w_px * scale
    h_cm = h_px * scale

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(0)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Cm(w_cm), height=Cm(h_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.line_spacing = 1.15
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(0)
    p_cap.paragraph_format.first_line_indent = Cm(0)
    add_formatted_runs(p_cap, caption_text.rstrip("."), font_size=13.0, base_bold=False, base_italic=False)

    sec_port = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_port.orientation = WD_ORIENT.PORTRAIT
    sec_port.page_width = Mm(210)
    sec_port.page_height = Mm(297)
    sec_port.top_margin = Mm(20)
    sec_port.bottom_margin = Mm(20)
    sec_port.left_margin = Mm(20)
    sec_port.right_margin = Mm(10)
    add_page_number_to_header(sec_port, show_number=True)


# ---------------------------------------------------------------------------
# Парсер Markdown -> Word (із підтримкою fenced code blocks і таблиць)
# ---------------------------------------------------------------------------

def render_markdown_lines(doc: Document, lines: list[str], img_base_dir: Path,
                          code_font_size: float = 9.5,
                          chapter_page_break: bool = True) -> None:
    i = 0
    pending_table_caption: str | None = None
    pending_table_num: str | None = None

    while i < len(lines):
        raw_line = lines[i]
        line = raw_line.strip()

        if not line or line == "---":
            i += 1
            continue

        if line.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines) and lines[i].strip().startswith("```"):
                i += 1
            add_code_block(doc, code_lines, font_size=code_font_size)
            continue

        if line.startswith("# "):
            add_chapter_heading(doc, line[2:].strip(), page_break=chapter_page_break)
            chapter_page_break = True
            i += 1
            continue

        if line.startswith("## "):
            add_sub_heading(doc, line[3:].strip())
            i += 1
            continue

        if line.startswith("#### "):
            add_sub_sub_heading(doc, line[5:].strip())
            i += 1
            continue

        if line.startswith("### "):
            heading_txt = line[4:].strip()
            if heading_txt.startswith("Висновки до розділу"):
                add_sub_heading(doc, heading_txt)
            else:
                add_sub_sub_heading(doc, heading_txt)
            i += 1
            continue

        if line.startswith("!["):
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            img_file = (img_base_dir / m.group(2)).resolve() if m else None
            i += 1
            cap_text = ""
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines) and lines[i].strip().startswith("Рисунок "):
                cap_text = lines[i].strip()
                i += 1
            if img_file and img_file.exists():
                add_landscape_figure(doc, img_file, cap_text)
            continue

        if line.startswith("Таблиця "):
            pending_table_caption = line
            m_num = re.match(r"Таблиця\s+([\d.]+)", line)
            pending_table_num = m_num.group(1) if m_num else None
            i += 1
            continue

        if line.startswith("|"):
            tbl_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            if len(tbl_lines) >= 3:
                headers = [c.strip() for c in tbl_lines[0].strip("|").split("|")]
                rows: list[list[str]] = []
                for tl in tbl_lines[2:]:
                    cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", tl.strip("|"))]
                    while len(cells) < len(headers):
                        cells.append("")
                    rows.append(cells[:len(headers)])
                cfg = resolve_table_config(pending_table_num, headers, rows)
                add_dstu_table(doc, pending_table_caption, pending_table_num, headers, rows, cfg)
                pending_table_caption = None
                pending_table_num = None
            continue

        if line.startswith("- ") or line.startswith("* "):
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
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith("#")
                or nxt.startswith("|")
                or nxt.startswith("- ")
                or nxt.startswith("* ")
                or nxt.startswith("![")
                or nxt.startswith("```")
                or nxt.startswith("Таблиця ")
                or nxt.startswith("Рисунок ")
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_parts.append(nxt)
            i += 1
        add_body_paragraph(doc, " ".join(para_parts), indent=True)


def split_intro_and_analogs(path_00: Path) -> tuple[list[str], list[str]]:
    """Розділяє 00_intro_and_analogs.md на частину до '## 1.2' (ВСТУП) і з '## 1.2' (1.2 + Висновки + Розд.2)."""
    lines = path_00.read_text(encoding="utf-8").splitlines()
    split_idx = None
    for idx, ln in enumerate(lines):
        if ln.strip().startswith("## 1.2"):
            split_idx = idx
            break
    if split_idx is None:
        raise RuntimeError(f"У {path_00} не знайдено заголовок '## 1.2'")
    part_a = [ln for ln in lines[:split_idx] if not ln.strip().startswith("# 1 ")]
    part_b = lines[split_idx:]
    return part_a, part_b


def read_domain_without_interim_conclusions(path_02: Path) -> list[str]:
    """Зчитує 02_domain_description.md і зупиняється перед '### Висновки до розділу 1'."""
    lines = path_02.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    for ln in lines:
        if ln.strip().startswith("### Висновки до розділу 1"):
            break
        out.append(ln)
    return out


# ---------------------------------------------------------------------------
# Компактні Додатки А, Б, В
# ---------------------------------------------------------------------------

def append_appendix_a(doc: Document, sql_dir: Path) -> None:
    """ДОДАТОК А: Повні лістинги SQL-скриптів sql/01..08 (без декоративних ліній -- =====)."""
    add_chapter_heading(doc, "ДОДАТОК А\nПовні лістинги SQL-скриптів бази даних", page_break=True)
    sql_files = [
        ("А.1 Файл sql/01_schema.sql (DDL схеми БД, 24 таблиці, 30 FK, 25 послідовностей)", "01_schema.sql"),
        ("А.2 Файл sql/02_roles_and_grants.sql (5 ролей та матриця GRANT/REVOKE)", "02_roles_and_grants.sql"),
        ("А.3 Файл sql/03_import_data.sql (ідемпотентний імпорт CSV та setval)", "03_import_data.sql"),
        ("А.4 Файл sql/04_triggers.sql (10 тригерів і 9 тригерних функцій)", "04_triggers.sql"),
        ("А.5 Файл sql/05_functions_procedures.sql (6 функцій і 5 процедур)", "05_functions_procedures.sql"),
        ("А.6 Файл sql/06_views.sql (3 представлення та 1 матеріалізоване представлення)", "06_views.sql"),
        ("А.7 Файл sql/07_queries.sql (22 аналітичних запити Q01–Q22)", "07_queries.sql"),
        ("А.8 Файл sql/08_indexes_optimization.sql (9 вторинних індексів оптимізації)", "08_indexes_optimization.sql"),
    ]
    divider_re = re.compile(r"^--\s*={5,}\s*$")
    for title, fname in sql_files:
        fpath = sql_dir / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Не знайдено {fpath}")
        add_sub_heading(doc, title)
        filtered_sql = [
            ln for ln in fpath.read_text(encoding="utf-8").splitlines()
            if not divider_re.match(ln.strip())
        ]
        add_code_block(doc, filtered_sql, font_size=8.0, line_spacing=0.95, left_indent_cm=0.5)


def build_snapshot_summary_rows(snap_path: Path) -> list[list[str]]:
    """Парсить docs/query_results_snapshot.md у компактний зведений реєстр Таблиці Б.1."""
    lines = snap_path.read_text(encoding="utf-8").splitlines()
    rows: list[list[str]] = []

    # 1. Запити Q01–Q22 (із зведеної таблиці секції 1 + 1-й приклад із секції ### QXX)
    q_first_row: dict[str, str] = {}
    cur_code: str | None = None
    in_sample_tbl = False
    sample_headers: list[str] = []
    for ln in lines:
        s = ln.strip()
        m_q = re.match(r"^###\s+(Q\d{2}):", s)
        if m_q:
            cur_code = m_q.group(1)
            in_sample_tbl = False
            sample_headers = []
            continue
        if s.startswith("## 2."):
            cur_code = None
            break
        if cur_code and s.startswith("|"):
            if not in_sample_tbl:
                sample_headers = [c.strip() for c in s.strip("|").split("|")]
                in_sample_tbl = True
            elif not set(s.replace("|", "").replace("-", "").strip()) <= {""}:
                vals = [c.strip() for c in s.strip("|").split("|")]
                pairs = [f"{h}={v}" for h, v in zip(sample_headers[:3], vals[:3]) if v]
                q_first_row[cur_code] = ", ".join(pairs)
                cur_code = None

    for ln in lines:
        s = ln.strip()
        m_sum = re.match(r"^\|\s*(?:\*\*)?(Q\d{2})(?:\*\*)?\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*(\d+)\s*\|$", s)
        if m_sum:
            code, purpose, rules, cnt = [x.strip() for x in m_sum.groups()]
            ex = q_first_row.get(code, "")
            desc = f"{purpose} ({rules})"
            if ex:
                desc += f"; приклад: {ex}"
            rows.append([code, cnt, desc])

    # 2. Функції (6) та Представлення (4)
    sec_mode = None
    cur_obj: str | None = None
    cur_cnt: str = "–"
    obj_hdrs: list[str] = []
    got_sample = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("## 2."):
            sec_mode = "fn"
            continue
        if s.startswith("## 3."):
            sec_mode = "vw"
            continue
        if s.startswith("## 4."):
            break
        if sec_mode in ("fn", "vw"):
            m_obj = re.match(r"^###\s+`?([a-z0-9_]+)`?$", s)
            if m_obj:
                cur_obj = m_obj.group(1)
                cur_cnt = "0"
                obj_hdrs = []
                got_sample = False
                continue
            m_cnt = re.search(r":\s*`?(\d+)`?\s*$", s)
            if cur_obj and ("row_count" in s or "COUNT(*)" in s) and m_cnt:
                cur_cnt = m_cnt.group(1)
                continue
            if cur_obj and not got_sample and s.startswith("|"):
                if not obj_hdrs:
                    obj_hdrs = [c.strip() for c in s.strip("|").split("|")]
                elif not set(s.replace("|", "").replace("-", "").strip()) <= {""}:
                    vals = [c.strip() for c in s.strip("|").split("|")]
                    pairs = [f"{h}={v}" for h, v in zip(obj_hdrs[:3], vals[:3]) if v]
                    kind = "Функція БД" if sec_mode == "fn" else "Представлення"
                    rows.append([cur_obj, cur_cnt, f"{kind}; 1-й рядок: {', '.join(pairs)}"])
                    got_sample = True

    # 3. Збережені процедури (5 кроків у транзакції ROLLBACK)
    in_proc = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("## 4."):
            in_proc = True
            continue
        if in_proc and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells and cells[0].isdigit() and len(cells) >= 4:
                rows.append([cells[1], "1 (ROLLBACK)", f"{cells[2]}; {cells[3]}"])

    return rows


def append_appendix_b(doc: Document, docs_dir: Path, data_dir: Path) -> None:
    """ДОДАТОК Б: Компактні зведені таблиці Б.1, Б.2 та чисті рамки-слоти під скриншоти."""
    add_chapter_heading(
        doc,
        "ДОДАТОК Б\nРезультати виконання запитів, програмних об’єктів та оптимізації продуктивності",
        page_break=True,
    )
    snap_path = docs_dir / "query_results_snapshot.md"
    bench_json_path = data_dir / "benchmark_results.json"
    if not snap_path.exists():
        raise FileNotFoundError(f"Не знайдено {snap_path}")
    if not bench_json_path.exists():
        raise FileNotFoundError(f"Не знайдено {bench_json_path}")

    # Б.1: Компактний зведений реєстр + 4 слоти скриншотів
    add_sub_heading(doc, "Б.1 Зведені результати виконання запитів, функцій, представлень та процедур")
    add_body_paragraph(
        doc,
        "У таблиці Б.1 наведено зведені результати тестування всіх 22 аналітичних запитів Q01–Q22, 6 збережених функцій, 4 представлень та 5 збережених процедур (у відкатуваній транзакції BEGIN ... ROLLBACK без зміни еталонних 126 534 рядків БД).",
        indent=True,
    )
    b1_rows = build_snapshot_summary_rows(snap_path)
    if len(b1_rows) != 37:
        raise RuntimeError(f"Очікувалося 37 рядків у Таблиці Б.1 (22 запити + 6 fn + 4 view + 5 sp), отримано {len(b1_rows)}")
    b1_headers = ["Код / Об’єкт БД", "Кількість рядків", "Короткий опис та зафіксований результат"]
    b1_chunks = [19, len(b1_rows) - 19]
    add_dstu_table(
        doc,
        "Таблиця Б.1 – Зведений реєстр результатів виконання SQL-запитів, функцій, представлень та процедур",
        "Б.1",
        b1_headers,
        b1_rows,
        {
            "widths": [4.2, 2.2, 11.6],
            "font_size": 8.5,
            "center_cols": {1},
            "chunks": b1_chunks,
            "start_new_page": True,
            "cell_pad_v": 22,
            "line_spacing": 1.0,
        },
    )

    placeholders_b1 = [
        ("Рисунок Б.1 – Скриншот виконання аналітичних запитів Q01 та Q04 у psql / DBeaver",
         "[Місце для вставки скриншота результатів виконання запитів Q01 та Q04 у psql / DBeaver]"),
        ("Рисунок Б.2 – Скриншот виконання запитів Q14, Q17, Q21 із віконними функціями",
         "[Місце для вставки скриншота результатів виконання запитів Q14, Q17, Q21 у psql / DBeaver]"),
        ("Рисунок Б.3 – Скриншот викликів збережених функцій та вибірки з представлень бази даних",
         "[Місце для вставки скриншота результатів виконання функцій fn_* та представлень vw_*/mv_*]"),
        ("Рисунок Б.4 – Скриншот виконання наскрізного сценарію збережених процедур у транзакції",
         "[Місце для вставки скриншота виклику процедур sp_* у відкатуваній транзакції]"),
    ]
    for cap, hint in placeholders_b1:
        add_screenshot_placeholder(doc, cap, hint)

    # Б.2: Зведена таблиця бенчмарку EXPLAIN (ANALYZE, BUFFERS) + 2 слоти скриншотів
    add_sub_heading(doc, "Б.2 Зведені результати індексної оптимізації EXPLAIN (ANALYZE, BUFFERS)")
    add_body_paragraph(
        doc,
        "У таблиці Б.2 подано порівняльні метрики виконання 5 контрольних запитів до та після створення 9 вторинних індексів (медіана 3 вимірів після 1 warm-up прогону, після виконання VACUUM ANALYZE).",
        indent=True,
    )
    bench_payload = json.loads(bench_json_path.read_text(encoding="utf-8"))
    b2_headers = [
        "Запит",
        "Основний план До -> Після",
        "Час До, мс",
        "Час Після, мс",
        "Прискор.",
        "Буфери До -> Після",
    ]
    b2_rows: list[list[str]] = []
    for item in bench_payload["results"]:
        b = item["before"]
        a = item["after"]
        b_prior = [n for n in b["scan_nodes"] if n.startswith("Seq Scan")] or b["scan_nodes"]
        a_prior = [n for n in a["scan_nodes"] if "idx_" in n] or [n for n in a["scan_nodes"] if "Index" in n] or a["scan_nodes"]
        b_scan = ", ".join(b_prior[:2]) if b_prior else "Seq Scan"
        a_scan = ", ".join(a_prior[:2]) if a_prior else "Index Scan"
        b2_rows.append([
            item["code"],
            f"{b_scan} -> {a_scan}",
            f"{b['median_execution_time_ms']:.3f}",
            f"{a['median_execution_time_ms']:.3f}",
            f"{item['speedup_x']:.2f}x",
            f"{b['median_shared_buffers_total']} -> {a['median_shared_buffers_total']} (-{item['buffer_reduction_pct']:.1f}%)",
        ])
    if len(b2_rows) != 5:
        raise RuntimeError(f"Очікувалося 5 рядків у Таблиці Б.2, отримано {len(b2_rows)}")

    add_dstu_table(
        doc,
        "Таблиця Б.2 – Зведені результати індексної оптимізації EXPLAIN (ANALYZE, BUFFERS)",
        "Б.2",
        b2_headers,
        b2_rows,
        {
            "widths": [1.4, 6.2, 2.0, 2.1, 1.9, 4.4],
            "font_size": 9.0,
            "center_cols": {0, 2, 3, 4, 5},
            "chunks": None,
            "start_new_page": False,
            "cell_pad_v": 30,
            "line_spacing": 1.0,
        },
    )

    placeholders_b2 = [
        ("Рисунок Б.5 – Скриншот плану виконання запиту Q03 до та після оптимізації",
         "[Місце для вставки скриншота EXPLAIN (ANALYZE, BUFFERS) запиту Q03 до та після оптимізації]"),
        ("Рисунок Б.6 – Скриншот планів виконання запитів Q08, Q11 та Q16 після оптимізації",
         "[Місце для вставки скриншота Index Only Scan (Heap Fetches: 0) для запитів Q08, Q11 та Q16]"),
    ]
    for cap, hint in placeholders_b2:
        add_screenshot_placeholder(doc, cap, hint)


def append_appendix_v(doc: Document, sample_csv_path: Path) -> None:
    """ДОДАТОК В: Зразок файлу імпортованих даних (перші 50 рядків flight_turnaround)."""
    add_chapter_heading(
        doc,
        "ДОДАТОК В\nЗразок файлу імпортованих даних (flight_turnaround, 50 рядків)",
        page_break=True,
    )
    if not sample_csv_path.exists():
        raise FileNotFoundError(f"Не знайдено {sample_csv_path}")
    add_body_paragraph(
        doc,
        "Нижче наведено заголовок і перші 50 записів CSV-файлу імпортованих даних візитів повітряних суден (data/sample_import_data.csv).",
        indent=True,
    )
    add_code_block(
        doc,
        sample_csv_path.read_text(encoding="utf-8").splitlines(),
        font_size=7.5,
        line_spacing=0.95,
        left_indent_cm=0.3,
    )


# ---------------------------------------------------------------------------
# Вбудований пост-генераційний аудит ДСТУ 3008:2015 (сувора безколірність і bold)
# ---------------------------------------------------------------------------

ALLOWED_BOLD_EXACT = {
    "ЗМІСТ",
    "КУРСОВА РОБОТА",
    "НАЦІОНАЛЬНИЙ ТЕХНІЧНИЙ УНІВЕРСИТЕТ УКРАЇНИ",
    "«КИЇВСЬКИЙ ПОЛІТЕХНІЧНИЙ ІНСТИТУТ ІМЕНІ ІГОРЯ СІКОРСЬКОГО»",
    "ЗАТВЕРДЖУЮ",
    "ЗАВДАННЯ",
    "НА КУРСОВУ РОБОТУ СТУДЕНТУ",
    "ЗАВДАННЯ НА КУРСОВУ РОБОТУ",
    "КАЛЕНДАРНИЙ ПЛАН",
}


def run_dstu_audit(docx_path: Path) -> None:
    """Перевіряє .docx на 0 <w:shd>, 0 кольорів, 0 забороненого bold, 0 —/`/**, наявність БП-19 і [1]..[12]."""
    with zipfile.ZipFile(str(docx_path), "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")

    errors: list[str] = []
    if "<w:shd" in doc_xml:
        errors.append("Знайдено заборонену фонову заливку <w:shd> у word/document.xml")

    bad_colors = [
        c for c in re.findall(r'<w:color\s+w:val="([^"]+)"', doc_xml)
        if c.lower() not in ("000000", "auto")
    ]
    if bad_colors:
        errors.append(f"Знайдено нечорні кольори в document.xml: {sorted(set(bad_colors))}")

    doc = Document(str(docx_path))
    all_paragraphs: list[str] = []
    for p in doc.paragraphs:
        txt = p.text
        all_paragraphs.append(txt)
        for bad_tok in ("`", "**", "—"):
            if bad_tok in txt:
                errors.append(f"Знайдено '{bad_tok}' у параграфі: {txt[:80]}")
        if txt.lstrip().startswith("##"):
            errors.append(f"Знайдено неперетворений markdown-заголовок: {txt[:80]}")

        is_heading = p.style.name in ("Heading 1", "Heading 2", "Heading 3")
        if not is_heading and txt.strip() not in ALLOWED_BOLD_EXACT:
            if any(r.bold for r in p.runs):
                errors.append(f"Заборонений bold у параграфі: {txt[:80]}")

    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                ctxt = cell.text
                for bad_tok in ("`", "**", "—"):
                    if bad_tok in ctxt:
                        errors.append(f"Знайдено '{bad_tok}' у таблиці: {ctxt[:80]}")
                for p in cell.paragraphs:
                    if any(r.bold for r in p.runs):
                        errors.append(f"Заборонений bold у комірці таблиці: {ctxt[:80]}")

    full_text = "\n".join(all_paragraphs)
    cnt_v1 = len(re.findall(r"^Висновки до розділу 1\s*$", full_text, flags=re.MULTILINE))
    if cnt_v1 != 1:
        errors.append(f"Очікувалося рівно 1 входження 'Висновки до розділу 1', знайдено {cnt_v1}")

    required_headings = [
        "ВСТУП",
        "1 АНАЛІЗ ОБ’ЄКТУ ДОСЛІДЖЕННЯ",
        "2 ПОСТАНОВКА ЗАВДАННЯ",
        "3 ПОБУДОВА ER-МОДЕЛІ",
        "4 РЕЛЯЦІЙНА МОДЕЛЬ БАЗИ ДАНИХ",
        "5 РЕАЛІЗАЦІЯ БАЗИ ДАНИХ",
        "6 СТВОРЕННЯ КОРИСТУВАЧІВ БАЗИ ДАНИХ",
        "7 РОБОТА З БАЗОЮ ДАНИХ",
        "ВИСНОВКИ",
        "СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ",
        "ДОДАТОК А",
        "ДОДАТОК Б",
        "ДОДАТОК В",
    ]
    for rh in required_headings:
        if rh not in full_text:
            errors.append(f"Відсутній обов’язковий заголовок: {rh}")

    if "БП-19" not in full_text:
        errors.append("У тексті документа відсутнє бізнес-правило БП-19")

    lit_pos = full_text.rfind("СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ")
    body_before_lit = full_text[:lit_pos] if lit_pos != -1 else full_text
    for num in range(1, 13):
        if f"[{num}]" not in body_before_lit:
            errors.append(f"Джерело [{num}] не процитоване в основному тексті (висяче посилання)")
    bad_refs = re.findall(r"\[(1[3-9]|[2-9]\d)\]", body_before_lit)
    if bad_refs:
        errors.append(f"Знайдено неіснуючі посилання на джерела: {bad_refs}")

    if errors:
        msg = "\n".join("  - " + e for e in errors[:20])
        raise AssertionError(f"Аудит ДСТУ 3008:2015 провалено ({len(errors)} зауважень):\n{msg}")

    print(
        f"DSTU audit PASSED: {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables, "
        f"0 <w:shd>, 0 non-black, 0 forbidden bold, 0 backticks/'**'/'—', БП-19 & [1]..[12] OK."
    )


# ---------------------------------------------------------------------------
# Головний сценарій збірки
# ---------------------------------------------------------------------------

def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    docs_dir = root_dir / "docs"
    sql_dir = root_dir / "sql"
    data_dir = root_dir / "data"
    out_path = docs_dir / "coursework_full.docx"

    required_docs = [
        "00_intro_and_analogs.md",
        "02_domain_description.md",
        "03_er_model_section.md",
        "04_relational_model.md",
        "05_implementation_and_roles.md",
        "06_sql_work_and_optimization.md",
        "07_conclusions_and_refs.md",
        "query_results_snapshot.md",
        "optimization_report.md",
    ]
    for fn in required_docs:
        if not (docs_dir / fn).exists():
            raise FileNotFoundError(f"Відсутній обов’язковий файл записки: {docs_dir / fn}")

    doc = Document()
    configure_dstu_styles(doc)
    enable_auto_update_fields(doc)

    # Секція 1: Титульний аркуш + Лист завдання (без номерів сторінок)
    sec1 = doc.sections[0]
    sec1.page_width = Mm(210)
    sec1.page_height = Mm(297)
    sec1.top_margin = Mm(20)
    sec1.bottom_margin = Mm(20)
    sec1.left_margin = Mm(20)
    sec1.right_margin = Mm(10)
    add_page_number_to_header(sec1, show_number=False)

    add_title_page(doc)
    add_task_sheet(doc)

    # Секція 2: ЗМІСТ + основний текст + Додатки А, Б, В (з наскрізною нумерацією PAGE)
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec2.orientation = WD_ORIENT.PORTRAIT
    sec2.page_width = Mm(210)
    sec2.page_height = Mm(297)
    sec2.top_margin = Mm(20)
    sec2.bottom_margin = Mm(20)
    sec2.left_margin = Mm(20)
    sec2.right_margin = Mm(10)
    add_page_number_to_header(sec2, show_number=True)

    add_toc_page(doc)

    intro_lines, rest_00_lines = split_intro_and_analogs(docs_dir / "00_intro_and_analogs.md")
    domain_11_lines = read_domain_without_interim_conclusions(docs_dir / "02_domain_description.md")

    render_markdown_lines(doc, intro_lines, docs_dir, chapter_page_break=True)
    render_markdown_lines(doc, domain_11_lines, docs_dir, chapter_page_break=True)
    render_markdown_lines(doc, rest_00_lines, docs_dir, chapter_page_break=True)

    for md_name in (
        "03_er_model_section.md",
        "04_relational_model.md",
        "05_implementation_and_roles.md",
        "06_sql_work_and_optimization.md",
        "07_conclusions_and_refs.md",
    ):
        lines = (docs_dir / md_name).read_text(encoding="utf-8").splitlines()
        render_markdown_lines(doc, lines, docs_dir, chapter_page_break=True)

    append_appendix_a(doc, sql_dir)
    append_appendix_b(doc, docs_dir, data_dir)
    append_appendix_v(doc, data_dir / "sample_import_data.csv")

    doc.save(str(out_path))
    print(f"Saved {out_path} ({out_path.stat().st_size:,} bytes)")
    run_dstu_audit(out_path)


if __name__ == "__main__":
    main()
