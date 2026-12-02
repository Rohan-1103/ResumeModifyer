from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.cdm.models import (
    Digest,
    FrozenModel,
    Identifier,
    Label,
    PositiveInt,
    SectionType,
    SkillCategory,
    SourceReference,
    Text,
)

Reason = Literal[
    "UNKNOWN_HEADING",
    "AMBIGUOUS_HEADING",
    "PROTECTED_CONTEXT",
    "EXPERIENCE_EVIDENCE",
    "UNVERIFIED_SOURCE",
    "POSITION_REVIEW",
    "EMPTY_SECTION",
]


class TextSlice(FrozenModel):
    block_id: Identifier
    start: Annotated[int, Field(strict=True, ge=0, le=100_000)]
    end: Annotated[int, Field(strict=True, ge=1, le=100_000)]
    text: Text

    @model_validator(mode="after")
    def extent(self) -> Self:
        if self.end <= self.start or self.end - self.start != len(self.text):
            raise ValueError("Invalid source slice")
        return self


class Category(FrozenModel):
    category_id: Identifier
    kind: Literal[
        "programming_languages",
        "frameworks",
        "databases",
        "tools",
        "cloud",
        "devops",
        "operating_systems",
    ]
    original_name: Label
    heading: TextSlice
    values: tuple[TextSlice, ...]


class SectionAnnotation(FrozenModel):
    section_id: Identifier
    section_type: SectionType
    proposed_types: tuple[SectionType, ...] = ()
    original_heading: Label = ""
    heading_block_id: Identifier | None = None
    member_ids: tuple[Identifier, ...]
    scope: tuple[Identifier, ...]
    source_reference: SourceReference | None = None
    requires_review: bool = False
    reasons: tuple[Reason, ...] = ()
    content_protected: Literal[True] = True
    categories: tuple[Category, ...] = ()


class Presence(FrozenModel):
    section_type: SectionType
    status: Literal["present", "absent", "ambiguous"]


class ClassificationRequest(FrozenModel):
    request_id: Identifier
    section_id: Identifier
    heading_block_id: Identifier
    allowed_types: tuple[SectionType, ...]
    allowlisted_heading: Label | None = None
    reasons: tuple[Reason, ...]
    source_digest: Digest
    revision: PositiveInt


class SectionAnalysis(FrozenModel):
    document_id: UUID
    source_sha256: Digest
    revision: PositiveInt
    document_digest: Digest
    source_order: tuple[Identifier, ...]
    sections: Annotated[tuple[SectionAnnotation, ...], Field(max_length=500)]
    presence: tuple[Presence, ...]
    retained_categories: tuple[SkillCategory, ...] = ()
    classification_requests: tuple[ClassificationRequest, ...] = ()
    grants_edit_permission: Literal[False] = False

    @model_validator(mode="after")
    def references(self) -> Self:
        members = [m for s in self.sections for m in s.member_ids]
        section_ids = {s.section_id for s in self.sections}
        if (
            len(section_ids) != len(self.sections)
            or len(members) != len(set(members))
            or set(members) != set(self.source_order)
            or len(set(self.source_order)) != len(self.source_order)
        ):
            raise ValueError("Section analysis has invalid coverage or IDs")
        for section in self.sections:
            if (
                section.heading_block_id is not None
                and section.heading_block_id not in section.member_ids
            ):
                raise ValueError("Heading must belong to its section")
            if section.requires_review != bool(section.reasons):
                raise ValueError("Review requires reasons")
            for category in section.categories:
                if section.section_type != "technical_skills" or any(
                    v.block_id not in section.member_ids
                    for v in (category.heading, *category.values)
                ):
                    raise ValueError("Invalid category source binding")
        if any(
            r.section_id not in section_ids
            or r.heading_block_id not in self.source_order
            or r.source_digest != self.document_digest
            or r.revision != self.revision
            for r in self.classification_requests
        ):
            raise ValueError("Invalid classifier request binding")
        return self
