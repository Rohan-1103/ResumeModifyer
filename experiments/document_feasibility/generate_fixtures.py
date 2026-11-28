"""Deterministic synthetic corpus; expectations come from authoring, never extraction."""

import json
from pathlib import Path

import pymupdf as fitz
from docx import Document
from docx.shared import Pt

ROOT = Path(__file__).parent
FIXTURES = ROOT / "fixtures"


def pdf_lines(family: str, variant: int) -> list[dict]:
    rows = [
        ("Alex Morgan", 36, 48, 18, True),
        ("alex@example.test | Bengaluru", 36, 76, 10, False),
        ("Professional Summary", 36, 116, 12, True),
        ("Software engineer building reliable services.", 36, 140, 11, False),
        ("Technical Skills", 36, 188, 12, True),
        ("Python, SQL", 36, 212, 11, False),
        ("Experience", 36, 260, 12, True),
        ("Software Engineer | Example Labs | 2022-2025", 36, 284, 11, False),
        ("Built internal services and maintained release tools.", 36, 308, 11, False),
        ("Education", 36, 364, 12, True),
        ("BSc Computer Science | Example University | 2022", 36, 388, 11, False),
    ]
    if family == "single" and variant == 1:
        rows = [(t, x, y, 13 if b and s == 12 else s, b) for t, x, y, s, b in rows]
    if family in {"two_column", "sidebar"}:
        # Compact enough for the narrowest column. Source order is column-major.
        rows[3] = ("Builds reliable services.", 36, 140, 11, False)
        rows[7] = ("Engineer | Example Labs", 326, 140, 11, False)
        rows[8] = ("Maintained release tools.", 326, 164, 11, False)
        rows[10] = ("BSc Computer Science", 326, 236, 11, False)
        rows[6] = ("Experience", 326, 116, 12, True)
        rows[9] = ("Education", 326, 212, 12, True)
        if family == "sidebar":
            rows = [
                (t, (x + 20 if variant == 0 and x >= 300 else x), y, s, b) for t, x, y, s, b in rows
            ]
            if variant == 1:
                # Right sidebar: the main column must be read before the skills sidebar.
                rows = [(t, 36 if x >= 300 else x, y, s, b) for t, x, y, s, b in rows]
                skills = [rows[4], rows[5]]
                rows = rows[:4] + rows[6:]
                positions = {
                    "Experience": 200,
                    "Engineer | Example Labs": 224,
                    "Maintained release tools.": 248,
                    "Education": 300,
                    "BSc Computer Science": 324,
                }
                rows = [(t, x, positions.get(t, y), s, b) for t, x, y, s, b in rows]
                rows += [(t, 380, 116 if b else 140, s, b) for t, x, y, s, b in skills]
        if family == "two_column" and variant == 1:
            rows = [(t, 306 if x >= 300 else x, y, s, b) for t, x, y, s, b in rows]
        if family == "two_column" and variant == 2:
            rows[1] = (
                "alex@example.test | Bengaluru | github.example.test/alex",
                36,
                76,
                10,
                False,
            )
    if family == "single" and variant == 2:
        rows[8] = ("- Built services and maintained release tools.", 36, 308, 11, False)
    if family == "single" and variant == 3:
        rows.extend(
            (f"Additional protected detail {i + 1}.", 36, 430 + 20 * i, 10, False)
            for i in range(10)
        )
    result = [
        {"text": t, "x": x, "baseline": y, "size": s, "bold": b, "page": 0}
        for t, x, y, s, b in rows
    ]
    if family == "multi_pdf":
        result.extend(
            [
                {
                    "text": "Experience",
                    "x": 36,
                    "baseline": 48,
                    "size": 12,
                    "bold": True,
                    "page": 1,
                },
                {
                    "text": "Earlier role | Example Systems | 2020-2022",
                    "x": 36,
                    "baseline": 72,
                    "size": 11,
                    "bold": False,
                    "page": 1,
                },
                {
                    "text": "Maintained documented operational procedures.",
                    "x": 36,
                    "baseline": 96,
                    "size": 11,
                    "bold": False,
                    "page": 1,
                },
            ]
        )
        if variant == 1:
            result.append(
                {
                    "text": "Supported a second internal product.",
                    "x": 36,
                    "baseline": 120,
                    "size": 11,
                    "bold": False,
                    "page": 1,
                }
            )
    return result


def make_pdf(path: Path, family: str, variant: int) -> dict:
    lines = pdf_lines(family, variant)
    with fitz.open() as doc:
        for _ in range(max(line["page"] for line in lines) + 1):
            doc.new_page(width=595, height=842)
        for line in lines:
            doc[line["page"]].insert_text(
                (line["x"], line["baseline"]),
                line["text"],
                fontsize=line["size"],
                fontname="hebo" if line["bold"] else "helv",
            )
        if family == "graphic":
            doc[0].draw_rect(fitz.Rect(20, 100, 575, 180), color=(0.2, 0.5, 0.7), width=2)
            if variant == 1:
                doc[0].insert_text((550, 600), "Rotated", rotate=90)
        if family == "scan":
            raster = doc[0].get_pixmap(
                matrix=fitz.Matrix(1 if variant == 0 else 0.5, 1 if variant == 0 else 0.5)
            )
            with fitz.open() as scanned:
                scanned.new_page(width=595, height=842).insert_image(
                    fitz.Rect(0, 0, 595, 842), stream=raster.tobytes("png")
                )
                scanned.save(path)
        else:
            doc.save(path)
    return {
        "expected_text": [line["text"] for line in lines],
        "landmarks": lines,
        "pages": max(line["page"] for line in lines) + 1,
        "page_size": [595, 842],
    }


def make_docx(path: Path, family: str, variant: int) -> dict:
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Pt(595), Pt(842)
    section.top_margin = section.bottom_margin = Pt(36)
    section.left_margin = section.right_margin = Pt(36)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Arial", Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    texts: list[str] = []

    def para(text: str, bold: bool = False, parent=None) -> None:
        paragraph = (parent if parent is not None else doc).add_paragraph()
        run = paragraph.add_run(text)
        run.font.name, run.font.size, run.bold = "Arial", Pt(12 if bold else 11), bold
        texts.append(text)

    para("Alex Morgan", True)
    para("Professional Summary", True)
    para("Software engineer building reliable services.")
    para("Technical Skills", True)
    para("Python, SQL")
    para("Experience", True)
    tables = []
    if family == "table":
        table = doc.add_table(rows=2, cols=2)
        table.autofit = False
        if variant == 0:
            table.style = "Table Grid"
        if variant == 2:
            table.cell(0, 0).merge(table.cell(0, 1))
        entries = [
            ["Example Labs", "2022-2025"],
            ["Software Engineer", "Maintained release tools."],
        ]
        if variant == 2:
            entries[0] = ["Example Labs | 2022-2025"]
        for ri, row in enumerate(entries):
            for ci, text in enumerate(row):
                cell = table.cell(ri, ci)
                cell.text = ""
                para(text, parent=cell)
        tables = entries
    else:
        para("Engineer | Example Labs | 2022-2025")
        para("Maintained release tools.")
        doc.add_page_break()
        para("Experience", True)
        para("Earlier role | Example Systems | 2020-2022")
        para("Maintained documented operational procedures.")
        if variant == 1:
            para("Supported a second internal product.")
    para("Education", True)
    para("BSc Computer Science | Example University | 2022")
    doc.save(str(path))
    return {
        "expected_text": texts,
        "tables": tables,
        "pages": 2 if family == "multi_docx" else 1,
        "page_size": [595, 842],
        "margins": [36, 36, 36, 36],
    }


def generate(output: Path = FIXTURES) -> list[dict]:
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for family, count, suffix in [
        ("single", 4, "pdf"),
        ("two_column", 3, "pdf"),
        ("sidebar", 2, "pdf"),
        ("table", 3, "docx"),
        ("multi_pdf", 2, "pdf"),
        ("multi_docx", 2, "docx"),
        ("scan", 2, "pdf"),
        ("graphic", 2, "pdf"),
    ]:
        for variant in range(count):
            fixture_id = f"{family}_{variant + 1:02}"
            path = output / f"{fixture_id}.{suffix}"
            expected = (make_pdf if suffix == "pdf" else make_docx)(path, family, variant)
            # Explicit independent expected protection, preserving duplicate headings.
            section = "unknown"
            protected = []
            for text in expected["expected_text"]:
                if text in {"Professional Summary", "Technical Skills", "Experience", "Education"}:
                    section = text
                if section not in {"Professional Summary", "Technical Skills"}:
                    protected.append(text)
            entries.append(
                {
                    "id": fixture_id,
                    "path": path.name,
                    "family": family,
                    "source_format": suffix,
                    "expected": expected,
                    "protected_text": protected,
                    "hypothesis": "unsupported"
                    if family in {"scan", "graphic"} or (family == "table" and variant == 2)
                    else "candidate",
                }
            )
    (output / "manifest.json").write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return entries


if __name__ == "__main__":
    generate()
