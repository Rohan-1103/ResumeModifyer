from collections.abc import Iterator, Mapping
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,127}$")]
PositiveInt = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
Index = Annotated[int, Field(strict=True, ge=0, le=100_000)]


def canonical_zero(value: float) -> float:
    return 0.0 if value == 0 else value


Point = Annotated[float, Field(strict=True, ge=0, le=14_400), AfterValidator(canonical_zero)]
PositivePoint = Annotated[float, Field(strict=True, gt=0, le=14_400)]
Fraction = Annotated[float, Field(strict=True, ge=0, le=1), AfterValidator(canonical_zero)]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


def valid_text(value: str) -> str:
    if any(
        (ord(c) < 32 and c not in "\t\r\n")
        or 0xD800 <= ord(c) <= 0xDFFF
        or ord(c) in {0xFFFE, 0xFFFF}
        for c in value
    ):
        raise ValueError("Invalid Unicode document text")
    return value


Text = Annotated[str, Field(max_length=100_000), AfterValidator(valid_text)]
Label = Annotated[str, Field(max_length=256), AfterValidator(valid_text)]


class FrozenModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        allow_inf_nan=False,
        hide_input_in_errors=True,
        validate_default=True,
        revalidate_instances="always",
    )

    @model_validator(mode="before")
    @classmethod
    def ordered_collections(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and any(
            isinstance(v, (set, frozenset, Iterator)) for v in data.values()
        ):
            raise ValueError("Document collections must be ordered")
        return data

    def model_copy(self, *, update: Mapping[str, Any] | None = None, deep: bool = False) -> Self:
        # Pydantic's default copy trusts updates. Document copies always validate and detach.
        data = self.model_dump(mode="python")
        data.update(update or {})
        return type(self).model_validate(data)


class Margins(FrozenModel):
    top: Point
    bottom: Point
    left: Point
    right: Point


class BoundingBox(FrozenModel):
    x0: Point
    y0: Point
    x1: Point
    y1: Point

    @model_validator(mode="after")
    def positive_area(self) -> Self:
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError("Source box must have positive area")
        return self


class Column(FrozenModel):
    column_id: Identifier
    bbox: BoundingBox


class Page(FrozenModel):
    page_number: Annotated[int, Field(strict=True, ge=1, le=100)]
    page_size: Literal["A4", "Letter", "Custom"] = "Custom"
    width_pt: PositivePoint
    height_pt: PositivePoint
    orientation: Literal["portrait", "landscape"]
    margins_pt: Margins
    columns: Annotated[tuple[Column, ...], Field(min_length=1, max_length=8)]
    rotation_degrees: Literal[0, 90, 180, 270] = 0

    @field_validator("rotation_degrees", mode="before")
    @classmethod
    def integer_rotation(cls, value: Any) -> Any:
        if type(value) is not int:
            raise ValueError("Page rotation must be an integer")
        return value

    @model_validator(mode="after")
    def geometry(self) -> Self:
        if (self.orientation == "portrait") != (self.width_pt <= self.height_pt):
            raise ValueError("Page orientation disagrees with dimensions")
        if self.margins_pt.left + self.margins_pt.right >= self.width_pt or (
            self.margins_pt.top + self.margins_pt.bottom >= self.height_pt
        ):
            raise ValueError("Page margins leave no content area")
        expected = {"A4": (595.276, 841.89), "Letter": (612, 792)}.get(self.page_size)
        if expected:
            sizes = sorted((self.width_pt, self.height_pt))
            if any(abs(a - b) > 1 for a, b in zip(sizes, expected, strict=True)):
                raise ValueError("Named page size disagrees with dimensions")
        for column in self.columns:
            if column.bbox.x1 > self.width_pt or column.bbox.y1 > self.height_pt:
                raise ValueError("Column exceeds page dimensions")
        for i, a in enumerate(self.columns):
            for b in self.columns[i + 1 :]:
                if min(a.bbox.x1, b.bbox.x1) > max(a.bbox.x0, b.bbox.x0) and (
                    min(a.bbox.y1, b.bbox.y1) > max(a.bbox.y0, b.bbox.y0)
                ):
                    raise ValueError("Page columns overlap")
        return self


class Layout(FrozenModel):
    pages: Annotated[tuple[Page, ...], Field(min_length=1, max_length=100)]
    page_count_verified: Annotated[bool, Field(strict=True)] = False

    @model_validator(mode="after")
    def page_sequence(self) -> Self:
        if tuple(p.page_number for p in self.pages) != tuple(range(1, len(self.pages) + 1)):
            raise ValueError("Pages must be contiguous and ordered from one")
        return self


class Style(FrozenModel):
    font_family: Label | None
    font_size_pt: Annotated[float, Field(strict=True, gt=0, le=144)] | None
    font_weight: Annotated[int, Field(strict=True, ge=100, le=900)] | None = 400
    color: Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#000000"
    italic: Annotated[bool, Field(strict=True)] = False
    underline: Annotated[bool, Field(strict=True)] = False
    alignment: Literal["left", "center", "right", "justify"] = "left"
    space_before_pt: Point = 0.0
    space_after_pt: Point = 0.0
    line_height_pt: PositivePoint | None = None
    indent_left_pt: Point = 0.0
    first_line_indent_pt: Annotated[
        float, Field(strict=True, ge=-2880, le=2880), AfterValidator(canonical_zero)
    ] = 0.0

    @field_validator("color")
    @classmethod
    def canonical_color(cls, value: str) -> str:
        return value.upper()


class SourceReference(FrozenModel):
    page: Annotated[int, Field(strict=True, ge=1, le=100)] | None = None
    bbox: BoundingBox | None = None
    column_id: Identifier | None = None
    part: Annotated[str, Field(max_length=256)] | None = None
    node_path: tuple[Index, ...] = ()
    confidence: Fraction = 1.0

    @model_validator(mode="after")
    def location(self) -> Self:
        if self.page is None and self.part is None:
            raise ValueError("Source reference requires a page or package part")
        if (self.bbox is not None or self.column_id is not None) and self.page is None:
            raise ValueError("Geometric references require a page")
        if self.node_path and self.part is None:
            raise ValueError("Node paths require a package part")
        if self.part is not None:
            path = PurePosixPath(self.part)
            if (
                not self.part
                or path.is_absolute()
                or path.as_posix() != self.part
                or (
                    ".." in path.parts
                    or "\\" in self.part
                    or ":" in self.part
                    or "\x00" in self.part
                )
            ):
                raise ValueError("Source package part must be a safe relative name")
        return self


class Link(FrozenModel):
    url: Annotated[str, Field(min_length=1, max_length=2048)] | None = None
    target_id: Identifier | None = None

    @model_validator(mode="after")
    def destination(self) -> Self:
        if (self.url is None) == (self.target_id is None):
            raise ValueError("Link requires exactly one destination")
        if self.url is not None:
            valid_text(self.url)
            if any(c.isspace() for c in self.url):
                raise ValueError("Link URL cannot contain whitespace")
            try:
                parsed = urlsplit(self.url)
                valid = (
                    parsed.scheme in {"http", "https"}
                    and bool(parsed.hostname)
                    and not parsed.username
                    and not parsed.password
                    and (parsed.port is None or parsed.port > 0)
                ) or (parsed.scheme == "mailto" and bool(parsed.path) and not parsed.netloc)
            except ValueError:
                valid = False
            if not valid:
                raise ValueError("Unsupported link destination")
        return self


class Content(FrozenModel):
    style_ref: Identifier | None = None
    source_reference: SourceReference | None = None
    evidence_ids: tuple[Identifier, ...] = ()


class TextRun(Content):
    run_id: Identifier
    text: Text
    link: Link | None = None


class Paragraph(Content):
    block_id: Identifier
    type: Literal["paragraph"]
    text: Text | None = None
    runs: tuple[TextRun, ...] = ()

    @model_validator(mode="after")
    def consistent_text(self) -> Self:
        if self.runs:
            combined = "".join(run.text for run in self.runs)
            if self.text is not None and self.text != combined:
                raise ValueError("Paragraph text disagrees with its runs")
            object.__setattr__(self, "text", combined)
        elif self.text is None:
            raise ValueError("Paragraph requires text or runs")
        return self


class TableCell(Content):
    cell_id: Identifier
    column: Annotated[int, Field(strict=True, ge=0, le=29)]
    row_span: Annotated[int, Field(strict=True, ge=1, le=200)] = 1
    column_span: Annotated[int, Field(strict=True, ge=1, le=30)] = 1
    blocks: tuple["Block", ...]


class TableRow(FrozenModel):
    row_id: Identifier
    cells: tuple[TableCell, ...]


class Table(Content):
    block_id: Identifier
    type: Literal["table"]
    column_widths_pt: Annotated[tuple[PositivePoint, ...], Field(min_length=1, max_length=30)]
    rows: Annotated[tuple[TableRow, ...], Field(min_length=1, max_length=200)]

    @model_validator(mode="after")
    def grid(self) -> Self:
        occupied: set[tuple[int, int]] = set()
        width = len(self.column_widths_pt)
        for r, row in enumerate(self.rows):
            if [c.column for c in row.cells] != sorted(c.column for c in row.cells):
                raise ValueError("Table cells must be in column order")
            for cell in row.cells:
                if r + cell.row_span > len(self.rows) or cell.column + cell.column_span > width:
                    raise ValueError("Table span exceeds its grid")
                for y in range(r, r + cell.row_span):
                    for x in range(cell.column, cell.column + cell.column_span):
                        if (y, x) in occupied:
                            raise ValueError("Table cells overlap")
                        occupied.add((y, x))
        if len(occupied) != len(self.rows) * width:
            raise ValueError("Table grid has uncovered cells")
        return self


class ListItem(FrozenModel):
    item_id: Identifier
    blocks: Annotated[tuple["Block", ...], Field(min_length=1)]


class ListBlock(Content):
    block_id: Identifier
    type: Literal["list"]
    ordered: Annotated[bool, Field(strict=True)] = False
    start: PositiveInt = 1
    items: Annotated[tuple[ListItem, ...], Field(min_length=1, max_length=1000)]


class ImageAsset(FrozenModel):
    asset_id: Identifier
    sha256: Digest
    mime_type: Literal["image/png", "image/jpeg", "image/webp"]
    width_px: Annotated[int, Field(strict=True, ge=1, le=20_000)]
    height_px: Annotated[int, Field(strict=True, ge=1, le=20_000)]

    @model_validator(mode="after")
    def pixel_budget(self) -> Self:
        if self.width_px * self.height_px > 100_000_000:
            raise ValueError("Image exceeds pixel budget")
        return self


class ImageBlock(Content):
    block_id: Identifier
    type: Literal["image"]
    asset_id: Identifier
    alt_text: Text = ""
    width_pt: PositivePoint
    height_pt: PositivePoint


class PageBreak(Content):
    block_id: Identifier
    type: Literal["page_break"]


class SectionBreak(Content):
    block_id: Identifier
    type: Literal["section_break"]
    break_kind: Literal["continuous", "next_page", "odd_page", "even_page"]
    target_section_id: Identifier | None = None


type Block = Annotated[
    Paragraph | Table | ListBlock | ImageBlock | PageBreak | SectionBreak,
    Field(discriminator="type"),
]
for _model in (TableCell, Table, ListItem, ListBlock):
    _model.model_rebuild()


class SkillCategory(Content):
    category_id: Identifier
    name: Label
    skills: tuple[
        Annotated[str, Field(min_length=1, max_length=256), AfterValidator(valid_text)], ...
    ]

    @field_validator("skills")
    @classmethod
    def meaningful_skills(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not s.strip() for s in value) or len(set(value)) != len(value):
            raise ValueError("Skills must be nonempty and nonduplicate within a category")
        return value


SectionType = Literal[
    "header",
    "professional_summary",
    "technical_skills",
    "experience",
    "education",
    "projects",
    "certifications",
    "additional",
    "unknown",
]
EDITABLE_SECTION_TYPES = {"professional_summary", "technical_skills"}


class Section(Content):
    section_id: Identifier
    section_type: SectionType
    original_heading: Label
    content_protected: Annotated[bool, Field(strict=True)] | None = None
    formatting_editable: Annotated[bool, Field(strict=True)] = True
    blocks: tuple[Block, ...] = ()
    categories: tuple[SkillCategory, ...] = ()

    @model_validator(mode="after")
    def mandatory_protection(self) -> Self:
        required = self.section_type not in EDITABLE_SECTION_TYPES
        if required and self.content_protected is False:
            raise ValueError("Section cannot weaken mandatory content protection")
        if self.content_protected is None:
            object.__setattr__(self, "content_protected", required)
        if self.categories and self.section_type != "technical_skills":
            raise ValueError("Skill categories belong in the technical skills section")
        return self


class Evidence(FrozenModel):
    evidence_id: Identifier
    kind: Literal["source", "user_confirmation", "user_edit"]
    source_reference: SourceReference | None = None

    @model_validator(mode="after")
    def source_evidence(self) -> Self:
        if self.kind == "source" and self.source_reference is None:
            raise ValueError("Source evidence requires a source location")
        return self


class ProtectionMetadata(FrozenModel):
    policy_version: Literal["1.0"] = "1.0"
    additional_locked_section_ids: tuple[Identifier, ...] = ()


class DocumentWarning(FrozenModel):
    code: Literal[
        "LAYOUT_REVIEW_REQUIRED",
        "UNSUPPORTED_LAYOUT",
        "DOCX_PAGE_COUNT_UNVERIFIED",
        "FONT_UNAVAILABLE",
        "LOW_CONFIDENCE",
        "SOURCE_REFERENCE_UNAVAILABLE",
    ]
    target_id: Identifier | None = None


class Document(FrozenModel):
    schema_version: Literal["1.0"]
    document_id: UUID
    source_format: Literal["pdf", "docx"]
    source_sha256: Digest
    revision: PositiveInt
    layout: Layout
    styles: Mapping[Identifier, Style]
    default_style_ref: Identifier = "body"
    sections: Annotated[tuple[Section, ...], Field(min_length=1, max_length=200)]
    evidence: tuple[Evidence, ...] = ()
    assets: tuple[ImageAsset, ...] = ()
    protection: ProtectionMetadata = ProtectionMetadata()
    extraction_confidence: Fraction = 1.0
    layout_status: Literal["unassessed", "supported", "unsupported"] = "unassessed"
    warnings: tuple[DocumentWarning, ...] = (DocumentWarning(code="LAYOUT_REVIEW_REQUIRED"),)

    @model_validator(mode="before")
    @classmethod
    def version_and_budget(cls, data: Any) -> Any:
        from app.cdm.validation import check_budget

        check_budget(data)
        if (
            isinstance(data, Mapping)
            and "schema_version" in data
            and data["schema_version"] != "1.0"
        ):
            raise PydanticCustomError(
                "unsupported_schema_version", "Unsupported CDM schema version; expected 1.0"
            )
        return data

    @field_validator("styles")
    @classmethod
    def immutable_styles(cls, styles: Mapping[str, Style]) -> Mapping[str, Style]:
        if not styles:
            raise ValueError("Document requires at least one style")
        return MappingProxyType(dict(styles))

    @field_serializer("styles")
    def serialize_styles(self, styles: Mapping[str, Style]) -> dict[str, Style]:
        return dict(styles)

    @model_validator(mode="after")
    def references(self) -> Self:
        from app.cdm.validation import check_wire_budget, validate_references

        validate_references(self)
        check_wire_budget(self)
        return self
