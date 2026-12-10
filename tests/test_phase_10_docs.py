#!/usr/bin/env python3
"""
Independent QA & compliance verification suite for Phase 10 (Final thesis .docx,
presentation .pptx, markdown sections, and Q&A live SQL scenarios).

Uses the scratch venv Python containing python-docx and python-pptx:
  /home/vasia/.gemini/antigravity/brain/e73bfe72-c17c-4991-9535-f066380be2b6/scratch/.venv/bin/python
"""

from __future__ import annotations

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


class Phase10DocsAndPresentationTests(unittest.TestCase):
    """Acceptance Criteria for Phase 10 deliverables."""

    def test_1_all_planned_files_exist_and_non_empty(self) -> None:
        expected_files = [
            "docs/00_intro_and_analogs.md",
            "docs/05_implementation_and_roles.md",
            "docs/06_sql_work_and_optimization.md",
            "docs/07_conclusions_and_refs.md",
            "scripts/build_full_docx.py",
            "docs/coursework_full.docx",
            "presentation/defense_slides.md",
            "presentation/qa_cheatsheet.md",
            "scripts/build_pptx.py",
            "presentation/defense_presentation.pptx",
        ]
        for rel in expected_files:
            path = PROJECT_ROOT / rel
            self.assertTrue(path.is_file(), f"Missing file: {rel}")
            self.assertGreater(path.stat().st_size, 0, f"Empty file: {rel}")

    def test_2_part1_docx_and_build_docx_intact(self) -> None:
        part1_path = PROJECT_ROOT / "docs" / "coursework_part1.docx"
        self.assertTrue(part1_path.is_file() and part1_path.stat().st_size > 1000)
        part1_doc = Document(str(part1_path))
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

    def test_3_coursework_full_docx_dstu_and_structure_audit(self) -> None:
        docx_path = PROJECT_ROOT / "docs" / "coursework_full.docx"
        doc = Document(str(docx_path))

        # Collect paragraph texts & check markdown leftovers / em-dashes
        para_texts: list[str] = []
        for idx, p in enumerate(doc.paragraphs):
            txt = p.text
            para_texts.append(txt)
            self.assertNotIn("`", txt, f"Backtick found in paragraph #{idx}: {txt[:120]}")
            self.assertNotIn("**", txt, f"'**' found in paragraph #{idx}: {txt[:120]}")
            self.assertNotIn("###", txt, f"'###' found in paragraph #{idx}: {txt[:120]}")

            is_code = any(r.font.name == "Courier New" for r in p.runs)
            if not is_code:
                self.assertNotIn(
                    "—",
                    txt,
                    f"Prohibited em-dash '—' in non-code paragraph #{idx}: {txt[:120]}",
                )

        # Check all table cells for markdown leftovers and em-dashes
        has_tbl_header = False
        has_cant_split = False
        for t_idx, tbl in enumerate(doc.tables):
            tbl_xml = tbl._tbl.xml
            if "w:tblHeader" in tbl_xml:
                has_tbl_header = True
            if "w:cantSplit" in tbl_xml:
                has_cant_split = True

            for r_idx, row in enumerate(tbl.rows):
                for c_idx, cell in enumerate(row.cells):
                    ctxt = cell.text
                    self.assertNotIn("`", ctxt, f"Backtick in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    self.assertNotIn("**", ctxt, f"'**' in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    self.assertNotIn("###", ctxt, f"'###' in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")
                    self.assertNotIn("—", ctxt, f"Em-dash '—' in table {t_idx} ({r_idx},{c_idx}): {ctxt[:80]}")

        self.assertTrue(has_tbl_header, "No w:tblHeader found in docx tables")
        self.assertTrue(has_cant_split, "No w:cantSplit found in docx tables")

        full_text = "\n".join(para_texts)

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

        # Check no forbidden appendix letters
        app_letters = re.findall(r"(?m)^ДОДАТОК\s+([А-ЯІЇЄҐ])\b", full_text)
        self.assertEqual(app_letters, ["А", "Б", "В"], f"Unexpected appendix letters: {app_letters}")
        self.assertFalse(set(app_letters) & FORBIDDEN_APPENDIX_LETTERS)

        # Exactly 1 occurrence of "Висновки до розділу 1"
        v1_matches = re.findall(r"(?m)^Висновки до розділу 1\s*$", full_text)
        self.assertEqual(len(v1_matches), 1, f"Expected 1 'Висновки до розділу 1', found {len(v1_matches)}")

        # References [1]..[12] cited in main body (before СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ)
        refs_pos = full_text.find("СПИСОК ВИКОРИСТАНОЇ ЛІТЕРАТУРИ")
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

    def test_4_presentation_pptx_and_defense_slides_audit(self) -> None:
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

        # Slide 4: er_model.png picture; Slide 5: db_schema.png picture; Slide 8: benchmark table
        slide4_pics = [s for s in prs.slides[3].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        slide5_pics = [s for s in prs.slides[4].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        self.assertGreaterEqual(len(slide4_pics), 1, "Slide 4 missing embedded ER diagram picture")
        self.assertGreaterEqual(len(slide5_pics), 1, "Slide 5 missing embedded DB schema picture")

        slide8_tables = [s for s in prs.slides[7].shapes if s.has_table]
        self.assertGreaterEqual(len(slide8_tables), 1, "Slide 8 missing benchmark table")
        slide8_tbl_text = "\n".join(
            cell.text for row in slide8_tables[0].table.rows for cell in row.cells
        )
        for qcode in ("Q04", "Q08", "Q11", "Q16", "Q03", "13.35x"):
            self.assertIn(qcode, slide8_tbl_text, f"Slide 8 benchmark table missing {qcode}")

        combined_pptx = "\n".join(all_slide_text)
        for metric in ("49", "126 534", "24", "30", "22", "13.35x"):
            self.assertIn(metric, combined_pptx, f"Metric '{metric}' missing in defense_presentation.pptx")

    def test_5_qa_cheatsheet_5_live_sql_scenarios_against_postgres(self) -> None:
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
        # psql returns "6000" and "(1 row)" without -At; extract integer line
        self.assertIn("6000", lines)


if __name__ == "__main__":
    unittest.main(verbosity=2)
