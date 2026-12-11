#!/usr/bin/env python3
"""
Генератор презентації до захисту курсової роботи (presentation/defense_presentation.pptx).
Формат 16:9 (13.333 x 7.5 in), рівно 10 слайдів у сучасному академічному стилі
(#1B365D, #F8FAFC, #2B6CB0) із вбудованими er_model.png, db_schema.png,
реальною таблицею бенчмарку з data/benchmark_results.json та Speaker Notes.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

NAVY = RGBColor(0x1B, 0x36, 0x5D)
BLUE = RGBColor(0x2B, 0x6C, 0xB0)
LIGHT_BG = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)
TEXT_MUTED = RGBColor(0x47, 0x55, 0x69)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
SOFT_BLUE = RGBColor(0xEB, 0xF4, 0xFF)
SOFT_TEAL = RGBColor(0xE6, 0xFF, 0xFA)
ROW_ALT = RGBColor(0xF1, 0xF5, 0xF9)
GOLD = RGBColor(0xD9, 0x77, 0x06)


def read_png_size(path: Path) -> tuple[int, int]:
    """Читає ширину й висоту PNG із заголовка IHDR без Pillow."""
    with path.open("rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Файл не є коректним PNG: {path}")
    w_px, h_px = struct.unpack(">II", header[16:24])
    return w_px, h_px


def add_picture_fit(slide, img_path: Path, left_in: float, top_in: float, max_w_in: float, max_h_in: float) -> None:
    """Вставляє PNG із збереженням пропорцій та центруванням у заданому прямокутнику."""
    w_px, h_px = read_png_size(img_path)
    scale = min(max_w_in / w_px, max_h_in / h_px)
    w_in = w_px * scale
    h_in = h_px * scale
    x_in = left_in + (max_w_in - w_in) / 2.0
    y_in = top_in + (max_h_in - h_in) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(w_in), height=Inches(h_in))


def set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header_bar(slide, title: str, subtitle: str, slide_num: int) -> None:
    """Додає стандартну верхню панель і нижній колонтитул для слайдів 2–9."""
    set_slide_bg(slide, LIGHT_BG)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.98))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.98), Inches(13.333), Inches(0.05))
    accent.fill.solid()
    accent.fill.fore_color.rgb = BLUE
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.12), Inches(11.3), Inches(0.78))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0

    p1 = tf.paragraphs[0]
    r1 = p1.add_run()
    r1.text = title
    r1.font.name = "Calibri"
    r1.font.size = Pt(24)
    r1.font.bold = True
    r1.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text = subtitle
    r2.font.name = "Calibri"
    r2.font.size = Pt(12.5)
    r2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # Номер слайда праворуч у шапці
    nb = slide.shapes.add_textbox(Inches(12.1), Inches(0.28), Inches(0.8), Inches(0.4))
    ntf = nb.text_frame
    np = ntf.paragraphs[0]
    np.alignment = PP_ALIGN.RIGHT
    nr = np.add_run()
    nr.text = f"{slide_num} / 10"
    nr.font.name = "Calibri"
    nr.font.size = Pt(13)
    nr.font.bold = True
    nr.font.color.rgb = RGBColor(0x93, 0xC5, 0xFD)

    # Нижній колонтитул
    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.16), Inches(12.2), Inches(0.26))
    ftf = ft.text_frame
    fp = ftf.paragraphs[0]
    fr = fp.add_run()
    fr.text = "КПІ ім. Ігоря Сікорського • ФІОТ • ІП-56 • База даних наземного обслуговування ПС в аеропорту (PostgreSQL 16)"
    fr.font.name = "Calibri"
    fr.font.size = Pt(10)
    fr.font.color.rgb = TEXT_MUTED


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str | None = None,
    fill_color: RGBColor = WHITE,
    border_color: RGBColor = BORDER,
    header_color: RGBColor = BLUE,
):
    """Створює прямокутну картку з опційним заголовком і повертає text_frame для контенту."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.03
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = border_color
    card.line.width = Pt(1.0)

    body_top = top + 0.14
    if title:
        tb_hdr = slide.shapes.add_textbox(Inches(left + 0.18), Inches(top + 0.12), Inches(width - 0.36), Inches(0.36))
        htf = tb_hdr.text_frame
        htf.word_wrap = True
        htf.margin_left = htf.margin_right = htf.margin_top = htf.margin_bottom = 0
        hp = htf.paragraphs[0]
        hr = hp.add_run()
        hr.text = title
        hr.font.name = "Calibri"
        hr.font.size = Pt(15)
        hr.font.bold = True
        hr.font.color.rgb = header_color
        body_top = top + 0.50

    tb = slide.shapes.add_textbox(
        Inches(left + 0.18),
        Inches(body_top),
        Inches(width - 0.36),
        Inches(max(0.4, top + height - body_top - 0.12)),
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    return tf


def add_bullets(tf, items: list[tuple[str, str]], font_size: float = 12.5, space_after: float = 6) -> None:
    """Додає пункти списку формату (жирний префікс, звичайний текст)."""
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        if lead:
            r_lead = p.add_run()
            r_lead.text = lead
            r_lead.font.name = "Calibri"
            r_lead.font.size = Pt(font_size)
            r_lead.font.bold = True
            r_lead.font.color.rgb = TEXT_DARK
        if body:
            r_body = p.add_run()
            r_body.text = body
            r_body.font.name = "Calibri"
            r_body.font.size = Pt(font_size)
            r_body.font.color.rgb = TEXT_DARK


def set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def style_table_cell(cell, text: str, font_size: float = 11.5, bold: bool = False,
                     color: RGBColor = TEXT_DARK, bg: RGBColor | None = None,
                     align: PP_ALIGN = PP_ALIGN.LEFT) -> None:
    if bg is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.08)
    cell.margin_top = Inches(0.04)
    cell.margin_bottom = Inches(0.04)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = "Calibri"
    r.font.size = Pt(font_size)
    r.font.bold = bold
    r.font.color.rgb = color


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    bench_path = root_dir / "data" / "benchmark_results.json"
    er_png = root_dir / "diagrams" / "er_model.png"
    db_png = root_dir / "diagrams" / "db_schema.png"
    out_pptx = root_dir / "presentation" / "defense_presentation.pptx"

    bench_data = json.loads(bench_path.read_text(encoding="utf-8"))
    bench_rows = bench_data["results"]
    min_sp = min(float(item["speedup_x"]) for item in bench_rows)
    max_item = max(bench_rows, key=lambda item: float(item["speedup_x"]))
    max_sp = float(max_item["speedup_x"])
    max_code = str(max_item["code"])
    max_b_ms = float(max_item["before"]["median_execution_time_ms"])
    max_a_ms = float(max_item["after"]["median_execution_time_ms"])
    max_buf_item = max(bench_rows, key=lambda item: float(item["buffer_reduction_pct"]))
    max_buf_pct = float(max_buf_item["buffer_reduction_pct"])
    max_buf_code = str(max_buf_item["code"])
    max_buf_b = int(max_buf_item["before"]["median_shared_buffers_total"])
    max_buf_a = int(max_buf_item["after"]["median_shared_buffers_total"])

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # СЛАЙД 1: Титульний
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, NAVY)

    top_strip = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.14))
    top_strip.fill.solid()
    top_strip.fill.fore_color.rgb = BLUE
    top_strip.line.fill.background()

    tb_uni = s1.shapes.add_textbox(Inches(0.85), Inches(0.55), Inches(11.6), Inches(0.8))
    utf = tb_uni.text_frame
    utf.word_wrap = True
    up = utf.paragraphs[0]
    ur = up.add_run()
    ur.text = "НАЦІОНАЛЬНИЙ ТЕХНІЧНИЙ УНІВЕРСИТЕТ УКРАЇНИ\n«КИЇВСЬКИЙ ПОЛІТЕХНІЧНИЙ ІНСТИТУТ ІМЕНІ ІГОРЯ СІКОРСЬКОГО»"
    ur.font.name = "Calibri"
    ur.font.size = Pt(15)
    ur.font.bold = True
    ur.font.color.rgb = RGBColor(0xBF, 0xDB, 0xFE)

    tb_sub = s1.shapes.add_textbox(Inches(0.85), Inches(1.38), Inches(11.6), Inches(0.4))
    sp = tb_sub.text_frame.paragraphs[0]
    sr = sp.add_run()
    sr.text = "Факультет інформатики та обчислювальної техніки  •  Кафедра інформатики та програмної інженерії"
    sr.font.name = "Calibri"
    sr.font.size = Pt(13)
    sr.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    tb_main = s1.shapes.add_textbox(Inches(0.85), Inches(2.15), Inches(11.6), Inches(2.2))
    mtf = tb_main.text_frame
    mtf.word_wrap = True
    mp1 = mtf.paragraphs[0]
    mp1.space_after = Pt(10)
    mr1 = mp1.add_run()
    mr1.text = "КУРСОВА РОБОТА З ДИСЦИПЛІНИ «БАЗИ ДАНИХ»"
    mr1.font.name = "Calibri"
    mr1.font.size = Pt(17)
    mr1.font.bold = True
    mr1.font.color.rgb = RGBColor(0x60, 0xA5, 0xFA)

    mp2 = mtf.add_paragraph()
    mr2 = mp2.add_run()
    mr2.text = "База даних наземного обслуговування\nповітряних суден в аеропорту"
    mr2.font.name = "Calibri"
    mr2.font.size = Pt(36)
    mr2.font.bold = True
    mr2.font.color.rgb = WHITE

    tb_auth = s1.shapes.add_textbox(Inches(0.85), Inches(4.42), Inches(11.6), Inches(1.3))
    atf = tb_auth.text_frame
    atf.word_wrap = True
    ap = atf.paragraphs[0]
    ap.line_spacing = 1.35
    ar = ap.add_run()
    ar.text = (
        "Виконав: студент 2 курсу, гр. ІП-56, спец. 121 «ІПЗ» Левченко Данило\n"
        "Керівник: ___________________________\n"
        "СКБД: PostgreSQL 16 (Docker)  •  Київ – 2026"
    )
    ar.font.name = "Calibri"
    ar.font.size = Pt(15)
    ar.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    kpis = [
        ("24", "таблиці (3НФ)"),
        ("126 534", "рядки даних"),
        (f"до {max_sp:.2f}x", "прискорення SQL"),
        ("49 / 49", "автотестів PASS"),
    ]
    for idx, (val, lbl) in enumerate(kpis):
        kx = 0.85 + idx * 2.95
        box = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(kx), Inches(5.95), Inches(2.7), Inches(1.05))
        box.adjustments[0] = 0.08
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor(0x24, 0x46, 0x76)
        box.line.color.rgb = BLUE
        box.line.width = Pt(1.2)
        ktf = box.text_frame
        ktf.word_wrap = True
        kp1 = ktf.paragraphs[0]
        kp1.alignment = PP_ALIGN.CENTER
        kr1 = kp1.add_run()
        kr1.text = val
        kr1.font.name = "Calibri"
        kr1.font.size = Pt(22)
        kr1.font.bold = True
        kr1.font.color.rgb = WHITE
        kp2 = ktf.add_paragraph()
        kp2.alignment = PP_ALIGN.CENTER
        kr2 = kp2.add_run()
        kr2.text = lbl
        kr2.font.name = "Calibri"
        kr2.font.size = Pt(12)
        kr2.font.color.rgb = RGBColor(0xBF, 0xDB, 0xFE)

    set_notes(
        s1,
        "Добрий день, шановні члени комісії! До вашої уваги курсова робота з дисципліни «Бази даних» "
        "на тему «База даних наземного обслуговування повітряних суден в аеропорту», виконана "
        "студентом другого курсу групи ІП-56 Левченком Данилом. Робота охоплює повний цикл проєктування й оптимізації БД.",
    )

    # =========================================================================
    # СЛАЙД 2: Актуальність, аналоги та мета роботи
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header_bar(s2, "Актуальність, огляд аналогів та мета роботи", "Обґрунтування власної реляційної моделі у PostgreSQL 16", 2)

    tf2_l = add_card(s2, 0.55, 1.25, 5.7, 5.7, "Проблематика та мета роботи", WHITE, BORDER, NAVY)
    add_bullets(tf2_l, [
        ("Критичність циклу Turnaround: ", "обслуговування ПС на стоянці триває 20–90 хв за жорстких лімітів SLA, обмежених стоянок, спецтехніки GSE та персоналу."),
        ("Ризики ручного обліку: ", "перетин слотів стоянок, залучення техніки з простроченою повіркою або персоналу без допуску, подвійний білінг нарядів SGHA."),
        ("Мета роботи: ", "спроєктувати та реалізувати в PostgreSQL 16 нормалізовану БД (3НФ), яка гарантує безконфліктність ресурсів, рольову безпеку, автоматизацію бізнес-логіки й високу швидкодію."),
        ("Практична цінність: ", "відкрита, відтворювана архітектура з готовим набором тригерів, функцій, процедур, аналітичних запитів і тестів."),
    ], font_size=13.5, space_after=10)

    tf2_r = add_card(s2, 6.45, 1.25, 6.33, 5.7, "Порівняння з промисловими аналогами", WHITE, BORDER, BLUE)
    tf2_r.paragraphs[0].text = "Промислові платформи орієнтовані на великі хаби та мають закриті схеми даних:"
    tf2_r.paragraphs[0].font.name = "Calibri"
    tf2_r.paragraphs[0].font.size = Pt(12.5)
    tf2_r.paragraphs[0].font.color.rgb = TEXT_MUTED

    t2 = s2.shapes.add_table(4, 4, Inches(6.63), Inches(2.2), Inches(5.97), Inches(4.45)).table
    t2.columns[0].width = Inches(1.55)
    t2.columns[1].width = Inches(1.52)
    t2.columns[2].width = Inches(1.50)
    t2.columns[3].width = Inches(1.40)
    h2 = ["Система", "Фокус", "Переваги", "Недоліки"]
    r2 = [
        ["INFORM GroundStar", "Оптимізація GSE і бригад", "Потужне планування", "Закрита БД, висока ціна"],
        ["SITA Airport Mgmt", "Великі аеропорти (AODB)", "Масштабованість, IATA", "Надлишкова складність"],
        ["Amadeus AODB", "Глобальні хаби", "Екосистема рейсів", "Закрита архітектура"],
    ]
    for j, ht in enumerate(h2):
        style_table_cell(t2.cell(0, j), ht, 11.5, True, WHITE, NAVY, PP_ALIGN.CENTER)
    for i, row in enumerate(r2, start=1):
        bg = WHITE if i % 2 == 1 else ROW_ALT
        for j, val in enumerate(row):
            style_table_cell(t2.cell(i, j), val, 11.5, j == 0, TEXT_DARK, bg)

    set_notes(
        s2,
        "Актуальність роботи зумовлена високою інтенсивністю процесів обслуговування рейсу на пероні за жорстких лімітів часу. "
        "Аналіз промислових систем INFORM GroundStar, SITA Airport Management та Amadeus AODB показав, що вони орієнтовані на великі хаби, "
        "мають закриті схеми та високу вартість. Метою роботи стало створення власної реляційної БД у PostgreSQL 16, яка поєднує прозору "
        "нормалізовану схему, строгий контроль конфліктів і готовий аналітично-білінговий контур.",
    )

    # =========================================================================
    # СЛАЙД 3: Предметна область та 19 бізнес-правил
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header_bar(s3, "Предметна область та 19 бізнес-правил", "Галузеві стандарти цивільної авіації та 6 операційних процесів", 3)

    stds = [
        ("IATA AHM", "Технологічні процедури на пероні, допуски GSE, коди затримок", NAVY),
        ("IATA SGHA", "Договори наземного обслуговування, версійні тарифи, білінг", BLUE),
        ("ICAO Annex 14", "Класифікація розмаху крила A–F та сумісність стоянок", TEAL),
    ]
    for idx, (st_t, st_d, st_c) in enumerate(stds):
        tf_s = add_card(s3, 0.55 + idx * 4.15, 1.22, 3.95, 1.15, st_t, SOFT_BLUE, BORDER, st_c)
        add_bullets(tf_s, [("", st_d)], font_size=12, space_after=2)

    procs = [
        ("1. Договори та тарифи", "БП-1, БП-2, БП-13: унікальні коди IATA/ICAO, неперетин активних договорів SGHA та версіонованих тарифів."),
        ("2. Візити та стоянки", "БП-3, БП-4, БП-5: сумісність габариту A–F, заборона накладок на стоянці, мін. час розвороту ПС."),
        ("3. Наряди та ресурси", "БП-6, БП-9, БП-11: формування нарядів лише на активні візити, відсутність подвійного бронювання персоналу й GSE."),
        ("4. Авіабезпека та допуски", "БП-7, БП-8, БП-10, БП-12: авторство за ролями, допуск L1–L4 >= вимог техніки, чинні акти повірок GSE."),
        ("5. Інциденти затримок", "БП-14, БП-15: коди затримок IATA, відповідальна сторона, узгодженість наряду та візиту ПС."),
        ("6. Білінг і тарифікація", "БП-16–БП-19: Completed-наряди, авіакомпанія договору, 1 рядок на наряд, узгодження TariffId за видом, ПС, валютою й датою."),
    ]
    for idx, (pt, pd) in enumerate(procs):
        col = idx % 3
        row = idx // 3
        tf_p = add_card(s3, 0.55 + col * 4.15, 2.58 + row * 2.18, 3.95, 1.98, pt, WHITE, BORDER, NAVY)
        add_bullets(tf_p, [("", pd)], font_size=12.0, space_after=4)

    set_notes(
        s3,
        "Предметна область спирається на стандарти IATA AHM, IATA SGHA та ICAO Annex 14. "
        "У системі виділено шість ключових бізнес-процесів і формалізовано дев’ятнадцять бізнес-правил. "
        "Вони охоплюють сумісність габаритів ПС зі стоянкою, неперетин інтервалів бронювання стоянок, техніки та персоналу, "
        "контроль чинності перонних допусків і повірок спецтехніки, а також захист від повторного білінгу та перевірку відповідності тарифу параметрам наряду й рахунку.",
    )

    # =========================================================================
    # СЛАЙД 4: Концептуальна ER-модель
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header_bar(s4, "Концептуальна ER-модель (Crow’s Foot, 3НФ)", "24 сутності та 30 зв’язків предметної області", 4)

    tf4 = add_card(s4, 0.55, 1.25, 4.35, 5.7, "Архітектура моделі", WHITE, BORDER, NAVY)
    add_bullets(tf4, [
        ("24 сутності: ", "9 довідкових, 7 ресурсно-договірних, 8 операційних і білінгових."),
        ("30 зв’язків: ", "строга цілісність, включно з 1:0..1 (ServiceOrder → InvoiceLine) та M:N (Employee ↔ Role через EmployeeRole)."),
        ("Відповідність 3НФ: ", "відсутні повторювані групи та транзитивні залежності неключових атрибутів."),
        ("Історичність прайсу: ", "invoice_line.applied_unit_price фіксує знімок ціни на дату виконання робіт."),
        ("Контрольована денормалізація: ", "invoice.total_amount оновлюється автоматично тригером."),
    ], font_size=12.5, space_after=8)

    img_card4 = s4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5.1), Inches(1.25), Inches(7.68), Inches(5.7))
    img_card4.adjustments[0] = 0.02
    img_card4.fill.solid()
    img_card4.fill.fore_color.rgb = WHITE
    img_card4.line.color.rgb = BORDER
    add_picture_fit(s4, er_png, 5.2, 1.32, 7.48, 5.56)

    set_notes(
        s4,
        "На четвертому слайді наведено концептуальну ER-модель у нотації Crow’s Foot, що складається з двадцяти чотирьох сутностей "
        "і тридцяти зв’язків. Уся схема відповідає третій нормальній формі: багатозначний зв’язок працівників і штатних ролей винесено "
        "в асоціативну сутність EmployeeRole, тарифи версіонуються за датами, а в позиціях рахунку зберігається фінансовий знімок ціни "
        "на момент білінгу, що захищає історичні документи від подальших змін прайсу. Для інцидентів затримок передбачено опціональну прив’язку до наряду.",
    )

    # =========================================================================
    # СЛАЙД 5: Фізична схема PostgreSQL 16 та рольова модель
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header_bar(s5, "Фізична схема PostgreSQL 16 та рольова модель", "Декларативні обмеження EXCLUDE USING gist і 5 ролей найменших привілеїв", 5)

    img_card5 = s5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(1.25), Inches(7.1), Inches(5.7))
    img_card5.adjustments[0] = 0.02
    img_card5.fill.solid()
    img_card5.fill.fore_color.rgb = WHITE
    img_card5.line.color.rgb = BORDER
    add_picture_fit(s5, db_png, 0.65, 1.32, 6.9, 5.56)

    tf5_top = add_card(s5, 7.85, 1.25, 4.93, 2.55, "Механізми PostgreSQL 16", WHITE, BORDER, NAVY)
    add_bullets(tf5_top, [
        ("5 обмежень EXCLUDE USING gist: ", "гарантують неперетин договорів, тарифів, стоянок, бригад і техніки."),
        ("25 SEQUENCE: ", "23 identity PK + seq_contract_number та seq_invoice_number."),
        ("GENERATED ALWAYS STORED: ", "авторозрахунок invoice_line.line_amount."),
    ], font_size=12, space_after=6)

    tf5_bot = add_card(s5, 7.85, 3.98, 4.93, 2.97, "5 системних ролей (REVOKE PUBLIC)", SOFT_BLUE, BORDER, BLUE)
    add_bullets(tf5_bot, [
        ("db_admin: ", "повне адміністрування схеми й даних."),
        ("handling_dispatcher: ", "візити, наряди, бригади, техніка, затримки (без білінгу)."),
        ("ramp_supervisor: ", "завершення нарядів + column-level UPDATE(status) на equipment."),
        ("billing_manager: ", "тарифи, договори, рахунки (без інспекцій GSE)."),
        ("analytics_viewer: ", "SELECT довідників/операцій та представлень (ізоляція від employee)."),
    ], font_size=11.5, space_after=4)

    set_notes(
        s5,
        "Фізичну схему реалізовано в PostgreSQL 16 із розширенням btree_gist, що дало змогу винести заборону часових накладок "
        "безпосередньо на рівень п’яти декларативних обмежень EXCLUDE USING gist. Використано двадцять п’ять послідовностей і "
        "генероване поле суми позиції рахунку. Розмежування доступу побудовано за принципом найменших привілеїв для п’яти ролей: "
        "зокрема, диспетчер не має доступу до білінгу, бригадир може оновлювати лише статус техніки, а аналітик повністю ізольований від персональних даних співробітників.",
    )

    # =========================================================================
    # СЛАЙД 6: Наповнення даними та серверна логіка
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header_bar(s6, "Наповнення даними та серверна логіка (Фази 6–7)", "Детермінований генератор, тригери, процедури, функції та представлення", 6)

    stats6 = [
        ("126 534", "рядки у 24 таблицях", "seed = 2026 за 1.2 с", NAVY),
        ("10", "тригерів БД", "9 функцій SECURITY DEFINER: 9 ROW + 1 STATEMENT", BLUE),
        ("11", "функцій та процедур", "6 fn_* + 5 sp_*", TEAL),
        ("4", "представлення", "3 VIEW + 1 MATERIALIZED", GOLD),
    ]
    for idx, (sv, st, ss, sc) in enumerate(stats6):
        tf_m = add_card(s6, 0.55 + idx * 3.12, 1.22, 2.92, 1.48, None, WHITE, BORDER, sc)
        p1 = tf_m.paragraphs[0]
        p1.alignment = PP_ALIGN.CENTER
        r1 = p1.add_run()
        r1.text = sv
        r1.font.name = "Calibri"
        r1.font.size = Pt(28)
        r1.font.bold = True
        r1.font.color.rgb = sc
        p2 = tf_m.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = st
        r2.font.name = "Calibri"
        r2.font.size = Pt(13)
        r2.font.bold = True
        r2.font.color.rgb = TEXT_DARK
        p3 = tf_m.add_paragraph()
        p3.alignment = PP_ALIGN.CENTER
        r3 = p3.add_run()
        r3.text = ss
        r3.font.name = "Calibri"
        r3.font.size = Pt(10)
        r3.font.color.rgb = TEXT_MUTED

    tf6_l = add_card(s6, 0.55, 2.92, 5.95, 4.03, "Детермінований імпорт і тригери", WHITE, BORDER, NAVY)
    add_bullets(tf6_l, [
        ("Конфліктно-вільний датасет: ", "6 000 візитів, 30 798 нарядів, 39 595 призначень бригад, 23 943 призначення GSE, 398 рахунків, 22 988 позицій."),
        ("Ідемпотентний імпорт: ", "TRUNCATE ... RESTART IDENTITY CASCADE + 24 \\copy + setval() усіх 25 послідовностей."),
        ("10 тригерів (9 ROW + 1 STATEMENT): ", "сумісність стоянки (БП-3, БП-5), симетричний контроль L1–L4 (БП-8), повірки GSE (БП-10), trg_validate_invoice_line (БП-17–БП-19), перерахунок total_amount (БП-16)."),
    ], font_size=12.5, space_after=8)

    tf6_r = add_card(s6, 6.72, 2.92, 6.06, 4.03, "Програмний інтерфейс (05–06)", WHITE, BORDER, TEAL)
    add_bullets(tf6_r, [
        ("6 функцій: ", "fn_get_active_tariff, fn_find_available_stands, fn_calculate_turnaround_cost, fn_get_expiring_permits_and_inspections, fn_airline_delay_stats, fn_equipment_utilization_rate."),
        ("5 процедур: ", "sp_schedule_turnaround, sp_create_service_order_with_resources, sp_complete_service_order, sp_generate_invoice_for_contract, sp_register_delay_incident."),
        ("4 представлення: ", "vw_active_turnaround_board (1 422), vw_gse_compliance_status (60), vw_airline_billing_summary (24), mv_delay_analytics_summary (1 726)."),
    ], font_size=12.5, space_after=8)

    set_notes(
        s6,
        "Для тестування реалістичних навантажень розроблено детермінований генератор, який безконфліктно заповнив усі двадцять чотири таблиці "
        "обсягом сто двадцять шість тисяч п’ятсот тридцять чотири рядки. Складні міжтабличні бізнес-правила забезпечують десять тригерів (9 рядкових та 1 операторний) "
        "у режимі SECURITY DEFINER, включно із симетричним контролем допусків та перерахунком сум рахунків. Прикладний інтерфейс БД складається із шести функцій, п’яти транзакційних процедур повного циклу та чотирьох "
        "представлень, серед яких одне матеріалізоване.",
    )

    # =========================================================================
    # СЛАЙД 7: Аналітичні SQL-запити Q01–Q22
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header_bar(s7, "Аналітичні SQL-запити Q01–Q22 (sql/07_queries.sql)", "Багатотабличні вибірки, 7 типів підзапитів, CTE та віконні функції", 7)

    tf7_l = add_card(s7, 0.55, 1.25, 5.45, 5.7, "Покриття SQL-конструкцій", WHITE, BORDER, NAVY)
    add_bullets(tf7_l, [
        ("22 запити (усі > 0 рядків): ", "кожен об’єднує від 2 до 6 таблиць із детермінованим ORDER BY."),
        ("7 різних видів підзапитів: ", "EXISTS (Q05), NOT EXISTS (Q06), корельований у HAVING (Q07), скалярний у SELECT (Q09), похідна таблиця у FROM (Q10), IN (Q12), > ALL (Q13)."),
        ("CTE та віконні функції: ", "WITH + RANK() (Q14), наростаюча сума SUM() OVER (Q17), DENSE_RANK() + частка % (Q18), LAG() для індексації тарифів (Q21)."),
        ("Рольова перевірка: ", "analytics_viewer успішно виконує всі 17 запитів без звернення до таблиць персоналу."),
    ], font_size=12.5, space_after=8)

    tf7_r = add_card(s7, 6.2, 1.25, 6.58, 5.7, "Ключові бізнес-зрізи на датасеті 126 534 рядків", WHITE, BORDER, BLUE)
    tf7_r.paragraphs[0].text = ""
    t7 = s7.shapes.add_table(8, 4, Inches(6.38), Inches(1.82), Inches(6.22), Inches(4.92)).table
    t7.columns[0].width = Inches(0.75)
    t7.columns[1].width = Inches(2.82)
    t7.columns[2].width = Inches(1.65)
    t7.columns[3].width = Inches(1.00)
    h7 = ["Код", "Призначення запиту", "SQL-техніка", "Рядків"]
    r7 = [
        ["Q01", "Активні договори SGHA та флот 2026", "LEFT JOIN, дати", "12"],
        ["Q04", "Черга активних нарядів (72 год)", "6 таблиць, фільтр", "626"],
        ["Q06", "Небілінгований пул Completed нарядів", "NOT EXISTS", "206"],
        ["Q13", "Топ-послуги дорожчі за Cabin & Catering", "Підзапит > ALL", "3"],
        ["Q14", "Топ-3 найдохідніші послуги в категорії", "CTE + RANK()", "16"],
        ["Q17", "Помісячна виручка з накопиченням", "SUM() OVER", "34"],
        ["Q21", "Динаміка тарифів 2024→2026 (%)", "LAG() OVER", "60"],
    ]
    for j, ht in enumerate(h7):
        style_table_cell(t7.cell(0, j), ht, 11, True, WHITE, NAVY, PP_ALIGN.CENTER)
    for i, row in enumerate(r7, start=1):
        bg = WHITE if i % 2 == 1 else ROW_ALT
        for j, val in enumerate(row):
            align = PP_ALIGN.CENTER if j in (0, 3) else PP_ALIGN.LEFT
            style_table_cell(t7.cell(i, j), val, 11, j == 0, TEXT_DARK, bg, align)

    set_notes(
        s7,
        "Розроблено двадцять два аналітичні запити, що охоплюють оперативну диспетчеризацію, контроль допусків, аналіз затримок "
        "і фінансовий аудит. У запитах використано сім різних видів підзапитів – EXISTS, NOT EXISTS, корельований, скалярний, похідну таблицю, IN і ALL, "
        "а також узагальнені табличні вирази CTE та віконні функції ранжування, накопичувальної суми і порівняння періодів через LAG. Усі двадцять два запити повертають непорожні результати.",
    )

    # =========================================================================
    # СЛАЙД 8: Індексна оптимізація (EXPLAIN ANALYZE)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header_bar(s8, "Індексна оптимізація (EXPLAIN ANALYZE, BUFFERS)", "9 вторинних індексів • VACUUM ANALYZE • Медіана 3 прогонів після warm-up", 8)

    tf8_top = add_card(s8, 0.55, 1.22, 12.23, 1.25, "Методика та типи індексів (sql/08_indexes_optimization.sql)", SOFT_BLUE, BORDER, NAVY)
    add_bullets(tf8_top, [
        ("9 цільових B-Tree індексів: ", "часткові покривні WHERE ... INCLUDE (idx_service_order_active_turnaround), складені покривні INCLUDE, FK-покривні та функціональний по UTC-даті."),
        ("Чесне порівняння: ", "без штучного вимкнення enable_seqscan; VACUUM ANALYZE перед кожним етапом забезпечив чистий Index Only Scan (Heap Fetches: 0)."),
    ], font_size=12, space_after=3)

    t8 = s8.shapes.add_table(6, 7, Inches(0.55), Inches(2.65), Inches(12.23), Inches(3.35)).table
    col_w8 = [0.85, 2.75, 2.95, 1.45, 1.15, 1.78, 1.30]
    for j, w in enumerate(col_w8):
        t8.columns[j].width = Inches(w)
    h8 = ["Запит", "Сканування ДО", "Сканування ПІСЛЯ", "Час До → Після", "Прискор.", "Буфери До → Після", "I/O зменш."]
    for j, ht in enumerate(h8):
        style_table_cell(t8.cell(0, j), ht, 11.5, True, WHITE, NAVY, PP_ALIGN.CENTER)

    short_after = {
        "Q04": "Index Scan (частковий покривний)",
        "Q08": "Index Only Scan (crew_assignment)",
        "Q11": "Index Only Scan (equipment_assignment)",
        "Q16": "Index Only Scan (invoice_line)",
        "Q03": "Подвійний Index Scan (ft + so)",
    }
    for i, item in enumerate(bench_rows, start=1):
        code = item["code"]
        b = item["before"]
        a = item["after"]
        bg = WHITE if i % 2 == 1 else ROW_ALT
        vals = [
            code,
            "Seq Scan",
            short_after.get(code, ", ".join(a["scan_nodes"][:1])),
            f"{b['median_execution_time_ms']:.3f} → {a['median_execution_time_ms']:.3f} мс",
            f"{item['speedup_x']:.2f}x",
            f"{b['median_shared_buffers_total']} → {a['median_shared_buffers_total']}",
            f"-{item['buffer_reduction_pct']:.1f}%",
        ]
        for j, v in enumerate(vals):
            align = PP_ALIGN.CENTER if j in (0, 3, 4, 5, 6) else PP_ALIGN.LEFT
            clr = TEAL if j in (4, 6) else TEXT_DARK
            style_table_cell(t8.cell(i, j), v, 11.5, j in (0, 4, 6), clr, bg, align)

    tf8_foot = add_card(s8, 0.55, 6.15, 12.23, 0.85, None, SOFT_TEAL, TEAL, TEAL)
    add_bullets(tf8_foot, [
        ("Підсумок оптимізації: ", f"діапазон прискорення {min_sp:.2f}x–{max_sp:.2f}x ({max_code}: {max_b_ms:.3f} → {max_a_ms:.3f} мс), скорочення звернень до shared buffers до {max_buf_pct:.1f}% ({max_buf_code}: {max_buf_b} → {max_buf_a} блоків)."),
    ], font_size=13, space_after=0)

    set_notes(
        s8,
        "На восьмому слайді показано результати індексної оптимізації. Створено дев’ять вторинних індексів, зокрема часткові, функціональні та покривні "
        "з конструкцією INCLUDE. Після обов’язкового VACUUM ANALYZE на всіх п’яти бенчмарк-запитах відбувся природний перехід від послідовного "
        f"сканування до Index Scan та Index Only Scan із нульовим читанням heap-сторінок без штучного вимкнення планувальника. Це дало прискорення {min_sp:.2f}x–{max_sp:.2f}x (максимум на запиті {max_code}) та "
        f"скоротило читання буферів до {max_buf_pct:.1f}% ({max_buf_code}).",
    )

    # =========================================================================
    # СЛАЙД 9: Автоматизація та тестування
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header_bar(s9, "Відтворюване розгортання та тестування", "Єдиний bash-конвеєр run_full_pipeline.sh і 49 інтеграційних тестів", 9)

    steps9 = [
        ("Крок 1", "01_schema + 02_roles\n→ test_phases_2_5.py (29 PASS)"),
        ("Крок 2", "generate_seed_data + 03..06 + MV\n→ test_phases_6_7.py (13 PASS)"),
        ("Крок 3", "08_indexes_optimization.sql\n+ VACUUM ANALYZE"),
        ("Крок 4", "benchmark_optimization.py\n→ JSON + Markdown звіт"),
        ("Крок 5", "capture_query_results.py\n→ test_phases_8_9.py (7 PASS)"),
    ]
    for idx, (st_lbl, st_txt) in enumerate(steps9):
        tf_st = add_card(s9, 0.55 + idx * 2.48, 1.28, 2.32, 1.68, st_lbl, SOFT_BLUE, BORDER, NAVY)
        add_bullets(tf_st, [("", st_txt)], font_size=11.5, space_after=2)

    t9 = s9.shapes.add_table(5, 4, Inches(0.55), Inches(3.22), Inches(12.23), Inches(3.6)).table
    t9.columns[0].width = Inches(2.9)
    t9.columns[1].width = Inches(1.4)
    t9.columns[2].width = Inches(6.53)
    t9.columns[3].width = Inches(1.4)
    h9 = ["Тест-сьют", "К-сть тестів", "Об’єкти перевірки", "Статус"]
    r9 = [
        ["tests/test_phases_2_5.py", "29", "Docker, розширення btree_gist, 24 таблиці, 30 FK, CHECK/EXCLUDE, права 5 ролей (SET ROLE)", "PASS"],
        ["tests/test_phases_6_7.py", "13", "Імпорт 126 534 рядків, 25 SEQUENCE, обидва порядки 03↔04, 10 тригерів (+/-), 11 функцій/процедур, 4 VIEW", "PASS"],
        ["tests/test_phases_8_9.py", "7", "P0/P2 регресія, 22 запити > 0, права analytics_viewer, 58 індексів, бенчмарк, знімок + ROLLBACK", "PASS"],
        ["РАЗОМ", "49", "Повний наскрізний цикл БД у PostgreSQL 16 (24 таблиці, 58 індексів, 126 534 рядки)", "49 / 49"],
    ]
    for j, ht in enumerate(h9):
        style_table_cell(t9.cell(0, j), ht, 12, True, WHITE, NAVY, PP_ALIGN.CENTER)
    for i, row in enumerate(r9, start=1):
        is_tot = (i == 4)
        bg = SOFT_TEAL if is_tot else (WHITE if i % 2 == 1 else ROW_ALT)
        for j, val in enumerate(row):
            align = PP_ALIGN.CENTER if j in (1, 3) else PP_ALIGN.LEFT
            clr = TEAL if j == 3 or is_tot else TEXT_DARK
            style_table_cell(t9.cell(i, j), val, 11.5, is_tot or j in (0, 3), clr, bg, align)

    set_notes(
        s9,
        "Відтворюваність проєкту забезпечує єдиний bash-конвеєр run_full_pipeline.sh, який розгортає базу з нуля, імпортує дані, "
        "проводить бенчмаркінг і формує звітні знімки результатів. Працездатність усіх шарів системи підтверджено трьома наборами інтеграційних тестів на "
        "реальному PostgreSQL 16 – усі сорок дев’ять перевірок, включно з рольовими обмеженнями і регресіями, проходять успішно.",
    )

    # =========================================================================
    # СЛАЙД 10: Висновки та готовність до демонстрації
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    set_slide_bg(s10, NAVY)

    tb10_h = s10.shapes.add_textbox(Inches(0.85), Inches(0.55), Inches(11.6), Inches(0.75))
    p10 = tb10_h.text_frame.paragraphs[0]
    r10 = p10.add_run()
    r10.text = "Висновки та напрями подальшого розвитку"
    r10.font.name = "Calibri"
    r10.font.size = Pt(28)
    r10.font.bold = True
    r10.font.color.rgb = WHITE

    tf10_l = add_card(s10, 0.85, 1.5, 5.75, 4.35, "Досягнуті результати", WHITE, BORDER, NAVY)
    add_bullets(tf10_l, [
        ("Повна нормалізована схема: ", "24 таблиці в 3НФ, 30 FK, 25 послідовностей, 5 обмежень EXCLUDE USING gist."),
        ("Бізнес-логіка та безпека: ", "19 бізнес-правил (БП-1–БП-19), 5 ролей СКБД, 10 тригерів, 11 процедур і функцій, 4 представлення."),
        ("Масштаб і швидкість: ", f"126 534 рядки даних, 22 аналітичних запити, 9 вторинних індексів із прискоренням {min_sp:.2f}x–{max_sp:.2f}x (буфери до -{max_buf_pct:.1f}%)."),
        ("Якість: ", "49/49 автотестів PASS і єдиний конвеєр відтворюваного розгортання."),
    ], font_size=13, space_after=8)

    tf10_r = add_card(s10, 6.85, 1.5, 5.63, 4.35, "Перспективи розвитку", RGBColor(0x24, 0x46, 0x76), BLUE, RGBColor(0x93, 0xC5, 0xFD))
    items10_r = [
        ("REST / GraphQL API: ", "розробка сервісного шару на FastAPI поверх наявних процедур sp_* та представлень."),
        ("Партиціювання журналів: ", "діапазонне секціонування flight_turnaround і service_order за роками при зростанні > 10 млн рядків."),
        ("Інтеграція з AODB / SITA: ", "потоковий прийом телеметрії прибуття/вильоту та автоматичне оновлення статусів стоянок."),
    ]
    for idx, (ld, bd) in enumerate(items10_r):
        p = tf10_r.paragraphs[0] if idx == 0 else tf10_r.add_paragraph()
        p.space_after = Pt(10)
        p.line_spacing = 1.2
        rl = p.add_run()
        rl.text = ld
        rl.font.name = "Calibri"
        rl.font.size = Pt(13)
        rl.font.bold = True
        rl.font.color.rgb = WHITE
        rb = p.add_run()
        rb.text = bd
        rb.font.name = "Calibri"
        rb.font.size = Pt(13)
        rb.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    tb10_f = s10.shapes.add_textbox(Inches(0.85), Inches(6.2), Inches(11.6), Inches(0.75))
    pf10 = tb10_f.text_frame.paragraphs[0]
    pf10.alignment = PP_ALIGN.CENTER
    rf10 = pf10.add_run()
    rf10.text = "Дякую за увагу! Готовий до запитань комісії та демонстрації роботи БД у PostgreSQL 16."
    rf10.font.name = "Calibri"
    rf10.font.size = Pt(20)
    rf10.font.bold = True
    rf10.font.color.rgb = RGBColor(0x93, 0xC5, 0xFD)

    set_notes(
        s10,
        "Отже, спроєктована база даних повністю автоматизує операційний, ресурсний і білінговий цикли наземного обслуговування "
        "повітряних суден, гарантує цілісність на рівні СКБД і демонструє високу швидкодію. Подальший розвиток передбачає додавання "
        "сервісного REST API на FastAPI, інтеграцію з AODB та партиціювання операційних журналів. Дякую за увагу, готовий відповісти на запитання комісії.",
    )

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))
    print(f"Generated {out_pptx} ({out_pptx.stat().st_size:,} bytes, {len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
