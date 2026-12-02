from types import SimpleNamespace
from uuid import uuid4

import pytest
from test_pdf_parser import IDENTITY, line, pdf_bytes, texts

from app.parsing.contracts import ParseLimits
from app.parsing.pdf import Producer, box, extract_pdf, read_lines

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("raw", [(1, 2, 3), (0, 0, float("nan"), 4), (2, 2, 1, 1)])
def test_bad_geometry_is_rejected(raw):
    with pytest.raises(ValueError):
        box(raw, 600, 800)


@pytest.mark.parametrize(
    "font,size,text", [("", 11, "A"), ("Helvetica", 200, "A"), ("Helvetica", 11, "\x00\ufffd")]
)
def test_missing_font_and_bad_encoding(font, size, text):
    raw = {
        "blocks": [
            {
                "lines": [
                    {
                        "dir": (1.0, 0.0),
                        "bbox": (40, 40, 100, 60),
                        "spans": [
                            {
                                "font": font,
                                "size": size,
                                "color": 0,
                                "flags": 0,
                                "chars": [{"c": text, "bbox": (40, 40, 100, 60)}],
                            }
                        ],
                    }
                ]
            }
        ]
    }
    page = SimpleNamespace(
        get_texttrace=lambda: [],
        get_links=lambda: [],
        get_text=lambda *args, **kwargs: raw,
        cropbox=SimpleNamespace(width=600),
    )
    reasons = set()
    lines, suspects = read_lines(page, reasons, ParseLimits())
    assert "FONT_ENCODING" in reasons
    assert lines[0]["runs"][0]["text"] == text.replace("\x00", "\ufffd")
    assert suspects == (len(text) if "\x00" in text else 0)


@pytest.mark.parametrize("kind,uri", [(1, None), (2, "javascript:alert(1)")])
def test_unsafe_link_not_activated(kind, uri):
    import pymupdf

    with pymupdf.open(stream=pdf_bytes([line("Visit")]), filetype="pdf") as pdf:
        page = pdf[0]

        # Link metadata can be supplied by a malformed/native adapter; validate independently.
        class PageProxy:
            def __getattr__(self, name):
                return getattr(page, name)

            def get_links(self):
                return [{"kind": kind, "uri": uri, "from": (0, 0, 600, 800)}]

        reasons = set()
        lines, _ = read_lines(PageProxy(), reasons, ParseLimits())
    assert "UNSAFE_LINK" in reasons and lines[0]["runs"][0]["link"] is None


def test_header_columns_footer():
    source = pdf_bytes(
        [
            line("Full width heading that crosses the middle of the page", y=30, fontsize=14),
            line("Left one", y=90),
            line("Left two", y=120),
            line("Right one", x=340, y=90),
            line("Right two", x=340, y=120),
            line("Full width footer that crosses the middle of the page", y=200, fontsize=14),
        ]
    )
    result = extract_pdf(source, IDENTITY)
    assert result.status == "parsed"
    assert texts(result)[1:5] == ["Left one", "Left two", "Right one", "Right two"]


def test_ambiguous_crossing_and_overlap():
    for source in [
        pdf_bytes(
            [line("Left"), line("Right", x=340), line("Long overlapping middle line" * 2, y=65)]
        ),
        pdf_bytes([line("First"), line("Overprint", x=45)]),
    ]:
        result = extract_pdf(source, IDENTITY)
        assert result.status == "needs_review"
        assert "AMBIGUOUS_READING_ORDER" in result.reasons


def test_three_column_layout_requires_review():
    result = extract_pdf(
        pdf_bytes(
            [
                line("One", x=30),
                line("Two", x=180),
                line("Three", x=400),
                line("Four", x=30, y=90),
                line("Five", x=180, y=90),
                line("Six", x=400, y=90),
            ]
        ),
        IDENTITY,
    )
    assert result.status == "needs_review" and "AMBIGUOUS_READING_ORDER" in result.reasons
    assert len(texts(result)) == 6


@pytest.mark.parametrize(
    "cells",
    [
        [],
        [[None, (200, 100, 360, 140)]],
        [[(40, 100, 200, 140), (200, 100, 360, 140)], [(40, 140, 180, 180), (180, 140, 360, 180)]],
    ],
)
def test_complex_table_keeps_original_lines(cells):
    found = SimpleNamespace(
        rows=[SimpleNamespace(cells=c) for c in cells], bbox=(40, 100, 360, 180)
    )
    producer = Producer(uuid4())
    lines = [{"bbox": (50, 110, 180, 130)}]
    reasons = set()
    items, rest = producer.tables(
        SimpleNamespace(find_tables=lambda: [found]), lines, 1, 600, 800, reasons
    )
    assert not items and rest == lines and "UNSUPPORTED_TABLE" in reasons


def test_text_crossing_cells_does_not_disappear():
    found = SimpleNamespace(
        rows=[SimpleNamespace(cells=[(40, 100, 200, 140), (200, 100, 360, 140)])],
        bbox=(40, 100, 360, 140),
    )
    reasons = set()
    lines = [{"bbox": (50, 110, 300, 130)}]
    items, rest = Producer(uuid4()).tables(
        SimpleNamespace(find_tables=lambda: [found]), lines, 1, 600, 800, reasons
    )
    assert rest == lines and not items and "UNSUPPORTED_TABLE" in reasons


@pytest.mark.parametrize("xref,ext", [(0, "png"), (1, "gif")])
def test_unsupported_images_are_explicit(xref, ext):
    page = SimpleNamespace(
        get_image_info=lambda **kw: [{"xref": xref}],
        parent=SimpleNamespace(extract_image=lambda _: {"ext": ext, "width": 1, "height": 1}),
    )
    reasons = set()
    assert Producer(uuid4()).images(page, 1, 600, 800, reasons) == []
    assert "UNSUPPORTED_IMAGE" in reasons


def test_whole_document_character_budget():
    result = extract_pdf(
        pdf_bytes([line("123")], [line("456")]), IDENTITY, ParseLimits(max_characters=5)
    )
    assert result.reasons == ("RESOURCE_LIMIT",)


def test_page_rotation_is_explicit():
    import pymupdf

    with pymupdf.open(stream=pdf_bytes([line("Text")]), filetype="pdf") as pdf:
        pdf[0].set_rotation(90)
        result = extract_pdf(pdf.tobytes(), IDENTITY)
    assert result.status == "needs_review"
    assert result.document.layout.pages[0].rotation_degrees == 90
    assert texts(result) == ["Text"]
