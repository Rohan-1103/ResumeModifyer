"""CI/developer preflight with fixed synthetic text, never uploaded resume content."""

import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID

import pymupdf

from app.cdm.models import (
    BoundingBox,
    Column,
    Document,
    Layout,
    Margins,
    Page,
    Paragraph,
    Section,
    SourceReference,
    Style,
)
from app.reconstruction.renderer import render_layout
from app.reconstruction.service import ReconstructionError, build_layout


async def check() -> None:
    executable = os.environ.get("TEST_RECONSTRUCTION_CHROMIUM") or None
    if executable is not None and not Path(executable).is_file():
        raise SystemExit("Configured Chromium executable is missing.")
    text = "ResumeModifier renderer preflight"
    document = Document(
        schema_version="1.0",
        document_id=UUID(int=1),
        source_format="pdf",
        source_sha256="0" * 64,
        revision=1,
        layout=Layout(
            page_count_verified=True,
            pages=(
                Page(
                    page_number=1,
                    width_pt=400.0,
                    height_pt=500.0,
                    orientation="portrait",
                    margins_pt=Margins(top=36.0, bottom=36.0, left=36.0, right=36.0),
                    columns=(
                        Column(
                            column_id="column",
                            bbox=BoundingBox(x0=36.0, y0=36.0, x1=364.0, y1=464.0),
                        ),
                    ),
                ),
            ),
        ),
        styles={"body": Style(font_family="Arial", font_size_pt=11.0)},
        sections=(
            Section(
                section_id="body_section",
                section_type="unknown",
                original_heading="",
                blocks=(
                    Paragraph(
                        block_id="paragraph",
                        type="paragraph",
                        text=text,
                        source_reference=SourceReference(
                            page=1,
                            bbox=BoundingBox(x0=36.0, y0=40.0, x1=300.0, y1=56.0),
                        ),
                    ),
                ),
            ),
        ),
    )
    try:
        rendered = await render_layout(document, build_layout(document), executable_path=executable)
    except ReconstructionError as error:
        print(f"Synthetic sandboxed renderer preflight failed: {error}", file=sys.stderr)
        # This CLI has no document input. Native diagnostics only describe the fixed probe,
        # while the production renderer retains its sanitized exception boundary.
        if error.__context__ is not None:
            print(str(error.__context__), file=sys.stderr)
        raise SystemExit(1) from None
    with pymupdf.open(stream=rendered.pdf, filetype="pdf") as pdf:
        if len(pdf) != 1 or pdf[0].get_text().strip() != text:
            raise SystemExit("Synthetic renderer PDF text/page validation failed.")
    print(f"Sandboxed Chromium {rendered.browser_version}: PDF rendering and text checks passed.")


if __name__ == "__main__":
    asyncio.run(check())
