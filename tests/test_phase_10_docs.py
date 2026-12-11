#!/usr/bin/env python3
"""
Independent QA & compliance verification suite for Phases 10-11:
  - Phase 11 strict DSTU 3008:2015 audit for BOTH coursework_full.docx and coursework_part1.docx:
      * 0 <w:shd> elements (colorless tables & code blocks)
      * 0 non-black <w:color> elements (only 000000 or auto)
      * 0 bold=True inside ANY table cell
      * 0 bold=True in Normal/body/list/code paragraphs outside strict whitelist
      * 0 em-dash '—', 0 '`', 0 '**', 0 '###' across ALL paragraphs & tables
      * БП-19 and '19 бізнес-правил' present
      * Compact Appendix Б (Таблиця Б.1, Б.2, Рисунок Б.1..Б.6) & volume reduction vs backup
  - Backup files exist and are gitignored
  - 0 em-dashes '—' across all sql/*.sql, docs/*.md, presentation/*.md, README.md, MASTER_PLAN.md
  - Presentation .pptx (10 slides, 450-800 speaker notes words, diagrams, benchmark table, БП-19)
  - All 5 live SQL scenarios in presentation/qa_cheatsheet.md pass on PostgreSQL 16 (rolled back)

Uses the scratch venv Python containing python-docx and python-pptx:
  /home/vasia/.gemini/antigravity/brain/e73bfe72-c17c-4991-9535-f066380be2b6/scratch/.venv/bin/python
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import unittest
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "airport_ground_handling"
DB_USER = "postgres"
DB_PASSWORD = "postgres_dev_password_change_me"

FORBIDDEN_APPENDIX_LETTERS = set("ГЄІЇЙОЧЬ")

BOLD_WHITELIST_STYLES = {"Heading 1", "Heading 2", "Heading 3"}
BOLD_WHITELIST_EXACT = {
    "ЗМІСТ",
    "КУРСОВА РОБОТА",
    "ЗАВДАННЯ",
    "НА КУРСОВУ РОБОТУ СТУДЕНТУ",
}
BOLD_WHITELIST_SUBSTRINGS = (
    "НАЦІОНАЛЬНИЙ ТЕХНІЧНИЙ УНІВЕРСИТЕТ УКРАЇНИ",
    "«КИЇВСЬКИЙ ПОЛІТЕХНІЧНИЙ ІНСТИТУТ ІМЕНІ ІГОРЯ СІКОРСЬКОГО»",
    "ЗАТВЕРДЖУЮ",
    "ЗАВДАННЯ НА КУРСОВУ РОБОТУ",
    "КАЛЕНДАРНИЙ ПЛАН",
)


def run_psql(sql: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD
    return subprocess.run(
        [
            "psql",
            "-X",
            "-h",
            DB_HOST,
            "-p",
            DB_PORT,
            "-U",
            DB_USER,
            "-d",
            DB_NAME,
            "-v",
            "ON_ERROR_STOP=1",
        ],
        cwd=PROJECT_ROOT,
        env=env,
        input=sql,
        text=True,
        capture_output=True,
        check=False,
    )


def _is_bold_whitelisted(style_name: str, text: str) -> bool:
    stripped = text.strip()
    if style_name in BOLD_WHITELIST_STYLES:
        return True
    if stripped in BOLD_WHITELIST_EXACT:
        return True
    return any(sub in stripped for sub in BOLD_WHITELIST_SUBSTRINGS)


def _run_has_bold(run) -> bool:
    if run.bold is True:
        return True
    b_elems = run._element.xpath(".//w:b")
    for b in b_elems:
        val = b.get(qn("w:val"))
        if val is None or val.lower() not in ("0", "false"):
            return True
    return False


class Phase10DocsAndPresentationTests(unittest.TestCase):
    """Acceptance Criteria for Phase 10 and Phase 11 deliverables."""

    def _audit_docx_dstu_strict(self, docx_path: Path, label: str) -> tuple[Document, str]:
        doc = Document(str(docx_path))

        # 1. Zero <w:shd> elements in word/document.xml
        shd_nodes = doc.element.xpath(".//w:shd")
        self.assertEqual(
            len(shd_nodes),
            0,
            f"[{label}] Found {len(shd_nodes)} prohibited <w:shd> shading elements",
        )

        # 2. Zero non-black <w:color> elements in word/document.xml, headers/footers, and styles
        color_nodes = doc.element.xpath(".//w:color")
        bad_colors = [
            el.get(qn("w:val"))
            for el in color_nodes
            if (el.get(qn("w:val")) or "").lower() not in ("000000", "auto")
        ]
        self.assertEqual(
            bad_colors,
            [],
            f"[{label}] Found non-black <w:color> values in document.xml: {bad_colors[:10]}",
        )

        for s_idx, sec in enumerate(doc.sections):
            for part_name, part_obj in (("header", sec.header), ("footer", sec.footer)):
                part_shd = part_obj._element.xpath(".//w:shd")
                self.assertEqual(
                    len(part_shd),
                    0,
                    f"[{label}] Found <w:shd> in section {s_idx} {part_name}",
                )
                part_bad_colors = [
                    el.get(qn("w:val"))
                    for el in part_obj._element.xpath(".//w:color")
                    if (el.get(qn("w:val")) or "").lower() not in ("000000", "auto")
                ]
                self.assertEqual(
                    part_bad_colors,
                    [],
                    f"[{label}] Found non-black <w:color> in section {s_idx} {part_name}: {part_bad_colors}",
                )

        for style_name in ("Normal", "Heading 1", "Heading 2", "Heading 3", "Table Grid"):
            if style_name in doc.styles:
                st_el = doc.styles[style_name]._element
                st_bad_colors = [
                    el.get(qn("w:val"))
                    for el in st_el.xpath(".//w:color")
                    if (el.get(qn("w:val")) or "").lower() not in ("000000", "auto")
                ]
                self.assertEqual(
                    st_bad_colors,
                    [],
                    f"[{label}] Found non-black <w:color> in style '{style_name}': {st_bad_colors}",
                )

        # 3. Paragraphs: 0 `, **, ###, — (including code blocks), and strict bold whitelist
        para_texts: list[str] = []
        for idx, p in enumerate(doc.paragraphs):
            txt = p.text
            para_texts.append(txt)
            self.assertNotIn("`", txt, f"[{label}] Backtick in paragraph #{idx}: {txt[:120]}")
            self.assertNotIn("**", txt, f"[{label}] '**' in paragraph #{idx}: {txt[:120]}")
            self.assertNotIn("###", txt, f"[{label}] '###' in paragraph #{idx}: {txt[:120]}")
            self.assertNotIn("—", txt, f"[{label}] Em-dash '—' in paragraph #{idx}: {txt[:120]}")

            style_name = p.style.name if p.style is not None else ""
            if not _is_bold_whitelisted(style_name, txt):
                for r in p.runs:
                    self.assertFalse(
                        _run_has_bold(r),
                        f"[{label}] Non-whitelisted bold in paragraph #{idx} (style='{style_name}'): '{r.text[:80]}' / full='{txt[:100]}'",
                    )

        # 4. Tables: 0 `, **, ###, — AND 0 bold=True inside ANY table cell
        has_tbl_header = False
        has_cant_split = False
        table_texts: list[str] = []
        for t_idx, tbl in enumerate(doc.tables):
            tbl_xml = tbl._tbl.xml
            if "w:tblHeader" in tbl_xml:
                has_tbl_header = True
            if "w:cantSplit" in tbl_xml:
                has_cant_split = True

            for r_idx, row in enumerate(tbl.rows):
                for c_idx, cell in enumerate(row.cells):
                    ctxt = cell.text
                    table_texts.append(ctxt)
                    self.assertNotIn("`", ctxt, f"[{label}] Backtick in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    self.assertNotIn("**", ctxt, f"[{label}] '**' in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    self.assertNotIn("###", ctxt, f"[{label}] '###' in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    self.assertNotIn("—", ctxt, f"[{label}] Em-dash '—' in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    for p in cell.paragraphs:
                        for run in p.runs:
                            self.assertFalse(
                                _run_has_bold(run),
                                f"[{label}] Prohibited bold in table {t_idx} ({r_idx},{c_idx}): '{run.text[:80]}'",
                            )

        self.assertTrue(has_tbl_header, f"[{label}] No w:tblHeader found in docx tables")
        self.assertTrue(has_cant_split, f"[{label}] No w:cantSplit found in docx tables")

        combined_text = "\n".join(para_texts) + "\n" + "\n".join(table_texts)
        self.assertIn("БП-19", combined_text, f"[{label}] Missing 'БП-19'")
        self.assertIn("19 бізнес-правил", combined_text, f"[{label}] Missing '19 бізнес-правил'")
        return doc, "\n".join(para_texts)

    def test_1_all_planned_files_and_backups_exist_and_gitignored(self) -> None:
        expected_files = [
            "docs/00_intro_and_analogs.md",
            "docs/05_implementation_and_roles.md",
            "docs/06_sql_work_and_optimization.md",
            "docs/07_conclusions_and_refs.md",
            "scripts/build_full_docx.py",
            "docs/coursework_full.docx",
            "docs/coursework_part1.docx",
            "presentation/defense_slides.md",
            "presentation/qa_cheatsheet.md",
            "scripts/build_pptx.py",
            "presentation/defense_presentation.pptx",
            "docs/backup/coursework_full_before_phase11.docx",
            "docs/backup/coursework_part1_before_phase11.docx",
        ]
        for rel in expected_files:
            path = PROJECT_ROOT / rel
            self.assertTrue(path.is_file(), f"Missing file: {rel}")
            self.assertGreater(path.stat().st_size, 0, f"Empty file: {rel}")

        res_git = subprocess.run(
            ["git", "-C", str(PROJECT_ROOT), "status", "--porcelain"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(res_git.returncode, 0, res_git.stderr)
        self.assertNotIn(
            "docs/backup/",
            res_git.stdout,
            f"docs/backup/ must be gitignored, got:\n{res_git.stdout}",
        )

    def test_2_part1_docx_strict_dstu_and_build_docx_intact(self) -> None:
        part1_path = PROJECT_ROOT / "docs" / "coursework_part1.docx"
        part1_doc, _ = self._audit_docx_dstu_strict(part1_path, "coursework_part1.docx")
        self.assertGreater(len(part1_doc.paragraphs), 20)
        self.assertGreater(len(part1_doc.tables), 5)

        build_part1 = PROJECT_ROOT / "scripts" / "build_docx.py"
        self.assertTrue(build_part1.is_file())
        res = subprocess.run(
            ["python3", "-m", "py_compile", str(build_part1)],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_3_coursework_full_docx_dstu_compactness_and_structure_audit(self) -> None:
        docx_path = PROJECT_ROOT / "docs" / "coursework_full.docx"
        doc, full_text = self._audit_docx_dstu_strict(docx_path, "coursework_full.docx")

        # Required structural chapters/sections
        for heading in (
            "ЗМІСТ",
            "ВСТУП",
            "1 АНАЛІЗ ОБ",
            "2 ПОСТАНОВКА ЗАВДАННЯ",
            "3 ",
            "4 РЕЛЯЦІЙНА МОДЕЛЬ",
            "5 РЕАЛІЗАЦІЯ БАЗИ ДАНИХ",
            "6 СТВОРЕННЯ КОРИСТУВАЧІВ",
            "7 РОБОТА З БАЗОЮ ДАНИХ",
            "ВИСНОВКИ",
            "СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ",
            "ДОДАТОК А",
            "ДОДАТОК Б",
            "ДОДАТОК В",
        ):
            self.assertIn(heading, full_text, f"Missing structural heading '{heading}' in coursework_full.docx")

        # Check no forbidden appendix letters (in Heading 1 chapter headings)
        app_letters = [
            m.group(1)
            for p in doc.paragraphs
            if p.style is not None and p.style.name == "Heading 1"
            for m in [re.match(r"^ДОДАТОК\s+([А-ЯІЇЄҐ])\b", p.text.strip())]
            if m
        ]
        self.assertEqual(app_letters, ["А", "Б", "В"], f"Unexpected appendix letters: {app_letters}")
        self.assertFalse(set(app_letters) & FORBIDDEN_APPENDIX_LETTERS)

        # Exactly 1 occurrence of "Висновки до розділу 1"
        v1_matches = re.findall(r"(?m)^Висновки до розділу 1\s*$", full_text)
        self.assertEqual(len(v1_matches), 1, f"Expected 1 'Висновки до розділу 1', found {len(v1_matches)}")

        # References [1]..[12] cited in main body (before СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ heading)
        refs_pos = full_text.rfind("СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ")
        self.assertGreater(refs_pos, 0)
        body_before_refs = full_text[:refs_pos]
        for ref_num in range(1, 13):
            self.assertRegex(
                body_before_refs,
                rf"\[{ref_num}\]",
                f"Dangling reference [{ref_num}] not cited in body text",
            )
        extra_refs = re.findall(r"\[(\d+)\]", full_text)
        bad_refs = [r for r in extra_refs if int(r) > 12]
        self.assertEqual(bad_refs, [], f"Unexpected references > 12: {bad_refs}")

        # Landscape sections for er_model.png and db_schema.png + inline images + captions
        landscape_secs = [s for s in doc.sections if s.orientation == WD_ORIENT.LANDSCAPE]
        self.assertGreaterEqual(
            len(landscape_secs),
            2,
            f"Expected >= 2 LANDSCAPE sections for ER and DB schema diagrams, found {len(landscape_secs)}",
        )
        self.assertGreaterEqual(
            len(doc.inline_shapes),
            2,
            f"Expected >= 2 embedded images (er_model.png + db_schema.png), found {len(doc.inline_shapes)}",
        )
        self.assertIn("Рисунок 3.1", full_text)
        self.assertIn("Рисунок 5.1", full_text)

        # Compact Appendix B tables and screenshot slots (0 TOC hints, 0 'Вільямс')
        combined_text_and_tables = full_text + "\n" + "\n".join(
            cell.text for tbl in doc.tables for row in tbl.rows for cell in row.cells
        )
        self.assertNotIn("Оновіть поле змісту", combined_text_and_tables)
        self.assertNotIn("Вільямс", combined_text_and_tables)

        self.assertIn("Таблиця Б.1", full_text)
        self.assertIn("Таблиця Б.2", full_text)
        for fig_idx in range(1, 7):
            self.assertIn(f"Рисунок Б.{fig_idx}", full_text, f"Missing screenshot slot Рисунок Б.{fig_idx}")

        # Significant volume reduction vs pre-Phase-11 backup
        backup_doc = Document(str(PROJECT_ROOT / "docs" / "backup" / "coursework_full_before_phase11.docx"))
        self.assertLess(
            len(doc.paragraphs),
            len(backup_doc.paragraphs),
            f"Expected fewer paragraphs than backup ({len(doc.paragraphs)} vs {len(backup_doc.paragraphs)})",
        )
        self.assertLess(
            len(doc.tables),
            len(backup_doc.tables),
            f"Expected fewer tables than backup ({len(doc.tables)} vs {len(backup_doc.tables)})",
        )

        # Verify frozen benchmark_results.json sync across docs/06, docs/07, coursework_full.docx (Таблиця 7.5 & Таблиця Б.2)
        bench_data = json.loads((PROJECT_ROOT / "data" / "benchmark_results.json").read_text(encoding="utf-8"))
        bench_by_code = {item["code"]: item for item in bench_data["results"]}
        q03_speedup = float(bench_by_code["Q03"]["speedup_x"])
        q03_speedup_str = f"{q03_speedup:.2f}x"
        speedups = [float(item["speedup_x"]) for item in bench_data["results"]]
        min_sp_str = f"{min(speedups):.2f}x"
        max_sp_str = f"{max(speedups):.2f}x"

        doc06_text = (PROJECT_ROOT / "docs" / "06_sql_work_and_optimization.md").read_text(encoding="utf-8")
        doc07_text = (PROJECT_ROOT / "docs" / "07_conclusions_and_refs.md").read_text(encoding="utf-8")
        self.assertIn(q03_speedup_str, doc06_text, f"docs/06 missing Q03 speedup {q03_speedup_str}")
        self.assertIn(q03_speedup_str, doc07_text, f"docs/07 missing Q03 speedup {q03_speedup_str}")
        self.assertIn(min_sp_str, doc06_text, f"docs/06 missing min speedup {min_sp_str}")
        self.assertIn(max_sp_str, doc06_text, f"docs/06 missing max speedup {max_sp_str}")
        self.assertIn(q03_speedup_str, full_text, f"coursework_full.docx missing Q03 speedup {q03_speedup_str}")

        tbl_75 = None
        tbl_b2 = None
        for tbl in doc.tables:
            hdr = " | ".join(c.text.strip().replace("\n", " ") for c in tbl.rows[0].cells)
            if "Основне сканування (До)" in hdr and "Прискорення" in hdr:
                tbl_75 = tbl
            elif "Основний план До -> Після" in hdr and "Прискор." in hdr:
                tbl_b2 = tbl

        self.assertIsNotNone(tbl_75, "Missing Таблиця 7.5 in coursework_full.docx")
        self.assertIsNotNone(tbl_b2, "Missing Таблиця Б.2 in coursework_full.docx")

        for tbl_name, tbl, plan_col, speedup_col in (
            ("Таблиця 7.5", tbl_75, 2, 5),
            ("Таблиця Б.2", tbl_b2, 1, 4),
        ):
            rows_by_q = {
                row.cells[0].text.strip(): [c.text.strip() for c in row.cells]
                for row in tbl.rows[1:]
            }
            self.assertEqual(
                set(rows_by_q.keys()),
                {"Q04", "Q08", "Q11", "Q16", "Q03"},
                f"{tbl_name} missing benchmark rows: {rows_by_q.keys()}",
            )
            self.assertEqual(
                rows_by_q["Q03"][speedup_col],
                q03_speedup_str,
                f"{tbl_name} Q03 speedup mismatch: {rows_by_q['Q03'][speedup_col]} != {q03_speedup_str}",
            )
            for qcode, cols in rows_by_q.items():
                after_plan = cols[plan_col].split("->")[-1] if "->" in cols[plan_col] else cols[plan_col]
                self.assertTrue(
                    ("Index Scan" in after_plan or "Index Only Scan" in after_plan) and "idx_" in after_plan,
                    f"{tbl_name} row {qcode} after plan must use idx_* Index/Index Only Scan, got: '{cols[plan_col]}'",
                )
                self.assertNotIn(
                    "Seq Scan -> Seq Scan",
                    cols[plan_col],
                    f"{tbl_name} row {qcode} contains Seq Scan -> Seq Scan: '{cols[plan_col]}'",
                )

        # Table continuation markers, Times New Roman font, TOC field, updateFields
        self.assertIn("Продовження таблиці", full_text)
        normal_font = doc.styles["Normal"].font.name
        self.assertEqual(normal_font, "Times New Roman")

        doc_xml = doc.element.xml
        self.assertIn("TOC \\o", doc_xml, "Missing Word TOC field instruction")

        settings_el = doc.settings.element
        uf_el = settings_el.find(qn("w:updateFields"))
        self.assertIsNotNone(uf_el, "Missing w:updateFields in word/settings.xml")
        self.assertEqual(uf_el.get(qn("w:val")), "true")

    def test_4_zero_em_dashes_across_all_repo_sql_and_markdown(self) -> None:
        files_to_check: list[Path] = []
        files_to_check.extend(sorted((PROJECT_ROOT / "sql").glob("*.sql")))
        files_to_check.extend(sorted((PROJECT_ROOT / "docs").glob("*.md")))
        files_to_check.extend(sorted((PROJECT_ROOT / "presentation").glob("*.md")))
        files_to_check.append(PROJECT_ROOT / "README.md")
        files_to_check.append(PROJECT_ROOT / "MASTER_PLAN.md")

        self.assertGreater(len(files_to_check), 10)
        for path in files_to_check:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(
                "—",
                text,
                f"Prohibited em-dash '—' found in {path.relative_to(PROJECT_ROOT)}",
            )

    def test_5_presentation_pptx_and_defense_slides_audit(self) -> None:
        slides_md = (PROJECT_ROOT / "presentation" / "defense_slides.md").read_text(encoding="utf-8")
        md_slide_headers = re.findall(r"(?m)^## Слайд\s+(\d+)\.", slides_md)
        self.assertEqual(
            md_slide_headers,
            [str(i) for i in range(1, 11)],
            f"Expected 10 slides in defense_slides.md, got {md_slide_headers}",
        )

        prs = Presentation(str(PROJECT_ROOT / "presentation" / "defense_presentation.pptx"))
        self.assertEqual(len(prs.slides), 10, f"Expected 10 slides in pptx, got {len(prs.slides)}")

        all_slide_text: list[str] = []
        all_notes_words = 0
        for idx, slide in enumerate(prs.slides, start=1):
            self.assertTrue(slide.has_notes_slide, f"Slide {idx} missing notes_slide")
            notes_text = slide.notes_slide.notes_text_frame.text.strip()
            self.assertGreater(len(notes_text), 20, f"Slide {idx} has empty speaker notes")
            all_notes_words += len(notes_text.split())

            slide_texts = [notes_text]
            for shp in slide.shapes:
                if shp.has_text_frame:
                    slide_texts.append(shp.text_frame.text)
                if shp.has_table:
                    for row in shp.table.rows:
                        for cell in row.cells:
                            slide_texts.append(cell.text)
            all_slide_text.append("\n".join(slide_texts))

        self.assertGreaterEqual(all_notes_words, 450, f"Speaker notes too short: {all_notes_words} words")
        self.assertLessEqual(all_notes_words, 800, f"Speaker notes too long (>5 min): {all_notes_words} words")

        # Slide 1: 'Керівник'; Slide 7: 'HAVING (Q07)' and no 'WHERE (Q07)'
        self.assertIn("Керівник", all_slide_text[0], "Slide 1 missing 'Керівник'")
        self.assertIn("HAVING (Q07)", all_slide_text[6], "Slide 7 missing 'HAVING (Q07)'")
        self.assertNotIn("WHERE (Q07)", all_slide_text[6], "Slide 7 must not contain 'WHERE (Q07)'")

        # Slide 4: er_model.png picture; Slide 5: db_schema.png picture; Slide 8: benchmark table
        slide4_pics = [s for s in prs.slides[3].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        slide5_pics = [s for s in prs.slides[4].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        self.assertGreaterEqual(len(slide4_pics), 1, "Slide 4 missing embedded ER diagram picture")
        self.assertGreaterEqual(len(slide5_pics), 1, "Slide 5 missing embedded DB schema picture")

        bench_data = json.loads((PROJECT_ROOT / "data" / "benchmark_results.json").read_text(encoding="utf-8"))
        bench_by_code = {item["code"]: item for item in bench_data["results"]}
        q03_speedup_str = f"{float(bench_by_code['Q03']['speedup_x']):.2f}x"
        speedups = [float(item["speedup_x"]) for item in bench_data["results"]]
        min_sp_str = f"{min(speedups):.2f}x"
        max_sp_str = f"{max(speedups):.2f}x"

        self.assertIn(q03_speedup_str, slides_md, f"defense_slides.md missing Q03 speedup {q03_speedup_str}")
        self.assertIn(min_sp_str, slides_md, f"defense_slides.md missing min speedup {min_sp_str}")

        slide8_tables = [s for s in prs.slides[7].shapes if s.has_table]
        self.assertGreaterEqual(len(slide8_tables), 1, "Slide 8 missing benchmark table")
        slide8_tbl_text = "\n".join(
            cell.text for row in slide8_tables[0].table.rows for cell in row.cells
        )
        for qcode in ("Q04", "Q08", "Q11", "Q16", "Q03", q03_speedup_str):
            self.assertIn(qcode, slide8_tbl_text, f"Slide 8 benchmark table missing {qcode}")

        combined_pptx = "\n".join(all_slide_text)
        for metric in ("49/49", "126 534", "24", "30", "22", min_sp_str, max_sp_str, q03_speedup_str, "БП-19"):
            self.assertIn(metric, combined_pptx, f"Metric '{metric}' missing in defense_presentation.pptx")

    def test_6_qa_cheatsheet_5_live_sql_scenarios_against_postgres(self) -> None:
        qa_text = (PROJECT_ROOT / "presentation" / "qa_cheatsheet.md").read_text(encoding="utf-8")
        sql_blocks = re.findall(r"```sql\s*\n(.*?)\n```", qa_text, flags=re.DOTALL)
        self.assertEqual(len(sql_blocks), 5, f"Expected 5 SQL blocks in qa_cheatsheet.md, got {len(sql_blocks)}")

        for idx, block in enumerate(sql_blocks, start=1):
            stripped = block.strip()
            self.assertTrue(stripped.startswith("BEGIN;"), f"Scenario {idx} must start with BEGIN;")
            self.assertTrue(stripped.endswith("ROLLBACK;"), f"Scenario {idx} must end with ROLLBACK;")
            res = run_psql(stripped)
            self.assertEqual(
                res.returncode,
                0,
                f"Live SQL Scenario #{idx} failed on PostgreSQL 16:\nSTDERR:\n{res.stderr}\nSQL:\n{stripped}",
            )

        # Ensure flight_turnaround count remains 6000
        res_cnt = run_psql("SELECT COUNT(*) FROM flight_turnaround;")
        self.assertEqual(res_cnt.returncode, 0, res_cnt.stderr)
        lines = [l.strip() for l in res_cnt.stdout.splitlines() if l.strip()]
        self.assertIn("6000", lines)


if __name__ == "__main__":
    unittest.main(verbosity=2)
