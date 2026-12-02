"""Protocol only. U09 never invokes a provider or applies a classifier suggestion."""

from typing import Protocol

from app.cdm.models import Digest, FrozenModel, Identifier, PositiveInt, SectionType
from app.sections.contracts import ClassificationRequest


class ClassificationSuggestion(FrozenModel):
    request_id: Identifier
    section_id: Identifier
    source_digest: Digest
    revision: PositiveInt
    proposed_type: SectionType


class OptionalSectionClassifier(Protocol):
    async def classify(self, request: ClassificationRequest) -> ClassificationSuggestion: ...
