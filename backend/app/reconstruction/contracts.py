from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from app.cdm.models import (
    Block,
    BoundingBox,
    Digest,
    Fraction,
    FrozenModel,
    Identifier,
    Page,
    PositiveInt,
    PositivePoint,
    Style,
)

Reason = Literal[
    "UNSUPPORTED_LAYOUT",
    "UNSUPPORTED_BLOCK",
    "UNSUPPORTED_TABLE",
    "UNVERIFIED_SOURCE",
    "GEOMETRY_UNAVAILABLE",
    "FONT_FALLBACK",
    "STYLE_REVIEW",
    "PAGINATION_UNVERIFIED",
    "TABLE_APPEARANCE_UNVERIFIED",
    "NUMBERING_UNVERIFIED",
    "RENDER_REQUIRED",
]


class MappedStyle(FrozenModel):
    style_id: Identifier
    source: Style
    family: Literal["Arial", "Times New Roman", "Courier New"]
    size_pt: PositivePoint
    substituted: bool


class Placement(FrozenModel):
    block_id: Identifier
    column_id: Identifier
    bounds: BoundingBox
    width_pt: PositivePoint


class EditablePage(FrozenModel):
    metadata: Page
    mode: Literal["positioned", "flow"]
    blocks: tuple[Block, ...]
    placements: tuple[Placement, ...] = ()


class Reconstruction(FrozenModel):
    document_id: UUID
    revision: PositiveInt
    document_digest: Digest
    status: Literal["candidate", "needs_review", "blocked"]
    reasons: tuple[Reason, ...]
    pages: tuple[EditablePage, ...]
    styles: tuple[MappedStyle, ...]
    confidence: Fraction
    grants_edit_permission: Literal[False] = False


class RenderLimits(FrozenModel):
    timeout_seconds: Annotated[float, Field(gt=0, le=60)] = 20.0
    max_html_bytes: Annotated[int, Field(strict=True, ge=1024, le=16_000_000)] = 4_000_000
    max_pdf_bytes: Annotated[int, Field(strict=True, ge=1024, le=50_000_000)] = 10_000_000


class RenderedDocument(FrozenModel):
    document_digest: Digest
    pdf: Annotated[bytes, Field(max_length=50_000_000)]
    renderer: Literal["Chromium"] = "Chromium"
    browser_version: str
    # A successful render establishes visibility, not factual/user approval or fidelity.
    grants_edit_permission: Literal[False] = False
