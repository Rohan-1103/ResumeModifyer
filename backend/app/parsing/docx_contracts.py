from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.cdm.models import (
    Document,
    FrozenModel,
    Identifier,
    Label,
    ListBlock,
    Point,
    SourceReference,
)
from app.parsing.contracts import ParseLimits

DocxReason = Literal[
    "INVALID_DOCX",
    "UNSAFE_DOCUMENT",
    "ARCHIVE_LIMIT",
    "PAGE_LIMIT",
    "FILE_LIMIT",
    "RESOURCE_LIMIT",
    "PROCESSING_TIMEOUT",
    "PARSER_UNAVAILABLE",
    "HIDDEN_TEXT_EXCLUDED",
    "REVISION_TEXT_EXCLUDED",
    "UNSUPPORTED_DRAWING",
    "UNSUPPORTED_STRUCTURE",
    "UNSUPPORTED_TABLE",
    "UNSUPPORTED_NUMBERING",
    "UNSAFE_LINK",
    "UNSUPPORTED_STYLE",
]


class DOCXLimits(ParseLimits):
    max_expanded_bytes: Annotated[int, Field(strict=True, ge=1, le=200 * 1024 * 1024)] = (
        50 * 1024 * 1024
    )
    max_entries: Annotated[int, Field(strict=True, ge=1, le=5000)] = 1000
    max_compression_ratio: Annotated[int, Field(strict=True, ge=1, le=1000)] = 100


class StoryBinding(FrozenModel):
    kind: Literal["header", "footer"]
    variant: Literal["default", "first", "even"]
    section_id: Identifier
    inherited: bool
    enabled: bool


class NativeSection(FrozenModel):
    section_id: Identifier
    layout_index: Annotated[int, Field(strict=True, ge=0, le=99)]
    source_reference: SourceReference
    break_kind: Literal["continuous", "next_page", "odd_page", "even_page"]
    header_distance_pt: Point | None = None
    footer_distance_pt: Point | None = None
    gutter_pt: Point = 0.0
    different_first_page: bool = False
    stories: tuple[StoryBinding, ...] = ()


class Numbering(FrozenModel):
    block_id: Identifier
    num_id: Annotated[str, Field(pattern=r"^[0-9]{1,10}$")]
    level: Annotated[int, Field(strict=True, ge=0, le=8)]
    format: Label
    marker: Label


class DOCXParseResult(FrozenModel):
    status: Literal["parsed", "needs_review", "invalid", "rejected"]
    document: Document | None = None
    reasons: tuple[DocxReason, ...] = ()
    native_sections: tuple[NativeSection, ...] = ()
    numbering: tuple[Numbering, ...] = ()

    @model_validator(mode="after")
    def outcome(self) -> Self:
        if (self.document is not None) != (self.status in {"parsed", "needs_review"}):
            raise ValueError("Parse status and document disagree")
        if self.status != "parsed" and not self.reasons:
            raise ValueError("Non-success result requires a reason")
        if self.document is not None:
            from app.cdm.validation import models_in

            sections = {s.section_id for s in self.document.sections}
            if self.document.source_format != "docx" or len(self.native_sections) != len(
                self.document.layout.pages
            ):
                raise ValueError("Invalid DOCX layout binding")
            if len({s.section_id for s in self.native_sections}) != len(
                self.native_sections
            ) or tuple(s.layout_index for s in self.native_sections) != tuple(
                range(len(self.native_sections))
            ):
                raise ValueError("Invalid native section sequence")
            if any(
                s.section_id not in sections
                or s.source_reference.part is None
                or s.source_reference.page is not None
                or any(b.section_id not in sections for b in s.stories)
                for s in self.native_sections
            ):
                raise ValueError("Invalid section or story binding")
            lists = {n.block_id for n in models_in(self.document) if isinstance(n, ListBlock)}
            if {n.block_id for n in self.numbering} != lists or len(self.numbering) != len(lists):
                raise ValueError("Invalid numbering binding")
        return self
