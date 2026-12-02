from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.cdm.models import Digest, FrozenModel, Identifier, PositiveInt

Mode = Literal["A", "B"]
FontSize = Annotated[float, Field(strict=True, ge=8, le=36)]
Spacing = Annotated[float, Field(strict=True, ge=0, le=36)]
LineHeight = Annotated[float, Field(strict=True, ge=8, le=72)]


class StyleDelta(FrozenModel):
    font_size_pt: FontSize | None = None
    space_before_pt: Spacing | None = None
    space_after_pt: Spacing | None = None
    line_height_pt: LineHeight | None = None

    @model_validator(mode="after")
    def concrete_delta(self) -> Self:
        if not self.model_fields_set or any(
            getattr(self, key) is None for key in self.model_fields_set
        ):
            raise ValueError("A concrete formatting delta is required")
        return self


class ContentIntent(FrozenModel):
    # Inspection descriptors only. U22 must validate actual operation payloads independently.
    operation: Literal["replace_content", "insert", "delete", "reorder", "move"]
    target_id: Identifier
    destination_id: Identifier | None = None
    affected_ids: Annotated[tuple[Identifier, ...], Field(max_length=100)] = ()

    @model_validator(mode="after")
    def destination(self) -> Self:
        if (self.operation == "move") != (self.destination_id is not None):
            raise ValueError("Only a move requires a destination")
        if len(set(self.affected_ids)) != len(self.affected_ids):
            raise ValueError("Duplicate affected targets")
        return self


class FormatIntent(FrozenModel):
    operation: Literal["format"]
    target_id: Identifier
    changes: StyleDelta


type Intent = Annotated[ContentIntent | FormatIntent, Field(discriminator="operation")]


class OperationBatch(FrozenModel):
    document_id: UUID
    revision: PositiveInt
    document_digest: Digest
    operations: Annotated[tuple[Intent, ...], Field(min_length=1, max_length=100)]


class ProtectionCheck(FrozenModel):
    document_id: UUID
    revision: PositiveInt
    document_digest: Digest
    candidate_digest: Digest | None = None
    protected_hash: Digest
    mode: Mode
    protection_passed: Literal[True] = True
    grants_edit_permission: Literal[False] = False
