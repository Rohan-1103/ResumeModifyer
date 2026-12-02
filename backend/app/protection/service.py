"""Protected-content validation against trusted originals and server-selected mode."""

import hmac
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from app.cdm.baseline import OriginalDocument, protected_digest
from app.cdm.codec import CDMValidationError, document_data, load_document
from app.cdm.models import Document, Paragraph, ProtectionMetadata, Section, Style, TextRun
from app.protection.contracts import (
    ContentIntent,
    Mode,
    OperationBatch,
    ProtectionCheck,
    StyleDelta,
)
from app.sections.service import digest, identify_sections


class ProtectionError(ValueError):
    """Fixed sanitized codes only; no resume text, paths or raw validation errors."""


def checked_batch(batch: OperationBatch) -> OperationBatch:
    try:
        return OperationBatch.model_validate(batch)
    except ValidationError:
        raise ProtectionError("INVALID_OPERATION_INTENT") from None


def checked(document: Document) -> Document:
    try:
        return load_document(document_data(document))
    except (CDMValidationError, ValidationError):
        raise ProtectionError("INVALID_PROTECTION_DOCUMENT") from None


@dataclass(frozen=True)
class Target:
    node: BaseModel
    owner: Section
    style_id: str
    parent_id: str | None


def targets(document: Document) -> dict[str, Target]:
    result: dict[str, Target] = {}

    def visit(node: Any, inherited: str, owner: Section, parent_id: str | None) -> None:
        if isinstance(node, BaseModel):
            style_id = getattr(node, "style_ref", None) or inherited
            for key in (
                "section_id",
                "block_id",
                "row_id",
                "cell_id",
                "item_id",
                "run_id",
                "category_id",
            ):
                if hasattr(node, key):
                    identity = getattr(node, key)
                    result[identity] = Target(node, owner, style_id, parent_id)
                    parent_id = identity
                    break
            for key in type(node).model_fields:
                visit(getattr(node, key), style_id, owner, parent_id)
        elif isinstance(node, tuple):
            for child in node:
                visit(child, inherited, owner, parent_id)

    for section in document.sections:
        visit(section, document.default_style_ref, section, None)
    return result


def projection(document: Document, locked_ids: set[str]) -> str:
    # A detached projection adds locks; it never changes the caller's source or baseline.
    extra = tuple(s.section_id for s in document.sections if s.section_id in locked_ids)
    return protected_digest(
        document.model_copy(
            update={"protection": ProtectionMetadata(additional_locked_section_ids=extra)}
        )
    )


def locked_sections(original: Document) -> set[str]:
    locked = set(original.protection.additional_locked_section_ids)
    locked.update(s.section_id for s in original.sections if s.content_protected)
    index = targets(original)
    try:
        annotations = identify_sections(original)
    except ValueError:
        raise ProtectionError("PROTECTION_ANALYSIS_UNAVAILABLE") from None
    for annotation in annotations.sections:
        if annotation.requires_review or annotation.section_type not in {
            "technical_skills",
            "professional_summary",
        }:
            locked.update(index[m].owner.section_id for m in annotation.member_ids)
    return locked


def style_delta(before: Style, after: Style) -> None:
    old, new = before.model_dump(), after.model_dump()
    changed = {k: v for k, v in new.items() if v != old[k]}
    if not changed:
        return
    try:
        StyleDelta.model_validate(changed)
    except ValidationError:
        raise ProtectionError("FORMATTING_NOT_ALLOWED") from None
    if after.line_height_pt is not None and (
        after.font_size_pt is None or after.line_height_pt < after.font_size_pt
    ):
        raise ProtectionError("FORMATTING_NOT_ALLOWED")


def metadata(before: Document, after: Document) -> None:
    if before.model_dump(exclude={"sections", "styles", "revision"}) != after.model_dump(
        exclude={"sections", "styles", "revision"}
    ):
        raise ProtectionError("DOCUMENT_METADATA_CHANGED")
    if tuple(s.section_id for s in before.sections) != tuple(s.section_id for s in after.sections):
        raise ProtectionError("SECTION_STRUCTURE_CHANGED")
    for old, new in zip(before.sections, after.sections, strict=True):
        if old.model_dump(exclude={"blocks", "categories", "style_ref"}) != new.model_dump(
            exclude={"blocks", "categories", "style_ref"}
        ):
            raise ProtectionError("SECTION_POLICY_CHANGED")


def formatting(before: Document, after: Document) -> None:
    if set(before.styles) != set(after.styles):
        raise ProtectionError("STYLE_STRUCTURE_CHANGED")
    old_index, new_index = targets(before), targets(after)
    for key in before.styles:
        if before.styles[key] != after.styles[key]:
            style_delta(before.styles[key], after.styles[key])
            if any(
                t.style_id == key and not t.owner.formatting_editable
                for t in (*old_index.values(), *new_index.values())
            ):
                raise ProtectionError("FORMATTING_LOCKED")
    for key, new in new_index.items():
        old = old_index.get(key)
        if old is not None:
            if (
                isinstance(old.node, Paragraph)
                and isinstance(new.node, Paragraph)
                and old.node.text == new.node.text
            ):
                old_spans = run_spans(old, before, old_index)
                new_spans = run_spans(new, after, new_index)
                i = j = 0
                # Equal text has equal final endpoints. Inspect each shared range once.
                boundaries = sorted({end for end, _ in (*old_spans, *new_spans)})
                for end in boundaries:
                    style_delta(old_spans[i][1], new_spans[j][1])
                    if old_spans[i][0] == end:
                        i += 1
                    if new_spans[j][0] == end:
                        j += 1
            for field in ("width_pt", "height_pt", "column_widths_pt"):
                if getattr(old.node, field, None) != getattr(new.node, field, None):
                    raise ProtectionError("FORMATTING_NOT_ALLOWED")
            for field in ("source_reference", "evidence_ids"):
                if getattr(old.node, field, None) != getattr(new.node, field, None):
                    raise ProtectionError("PROVENANCE_CHANGED")
            if not new.owner.formatting_editable and (
                getattr(old.node, "style_ref", None) != getattr(new.node, "style_ref", None)
                or tuple(r.run_id for r in getattr(old.node, "runs", ()))
                != tuple(r.run_id for r in getattr(new.node, "runs", ()))
            ):
                raise ProtectionError("FORMATTING_LOCKED")
            if old.style_id != new.style_id:
                if not old.owner.formatting_editable or not new.owner.formatting_editable:
                    raise ProtectionError("FORMATTING_LOCKED")
                style_delta(before.styles[old.style_id], after.styles[new.style_id])
        else:
            if not new.owner.formatting_editable:
                raise ProtectionError("FORMATTING_LOCKED")
            parent = old_index.get(new.parent_id or "") or old_index[new.owner.section_id]
            style_delta(before.styles[parent.style_id], after.styles[new.style_id])
        if old is None and isinstance(new.node, TextRun):
            # Format-only run splits may reuse provenance already present in that source section.
            known = [
                t.node for t in old_index.values() if t.owner.section_id == new.owner.section_id
            ]
            if new.node.source_reference is not None and not any(
                getattr(n, "source_reference", None) == new.node.source_reference for n in known
            ):
                raise ProtectionError("PROVENANCE_CHANGED")
            if new.node.evidence_ids and not any(
                getattr(n, "evidence_ids", ()) == new.node.evidence_ids for n in known
            ):
                raise ProtectionError("PROVENANCE_CHANGED")


def run_spans(
    target: Target, document: Document, index: dict[str, Target]
) -> list[tuple[int, Style]]:
    paragraph = target.node
    assert isinstance(paragraph, Paragraph)
    if not paragraph.runs:
        return (
            [(len(paragraph.text or ""), document.styles[target.style_id])]
            if paragraph.text
            else []
        )
    output: list[tuple[int, Style]] = []
    end = 0
    for run in paragraph.runs:
        end += len(run.text)
        if run.text:
            output.append((end, document.styles[index[run.run_id].style_id]))
    return output


@dataclass(frozen=True)
class Guard:
    original: OriginalDocument
    current: Document
    mode: Mode
    locked: frozenset[str]

    @classmethod
    def create(
        cls, original: OriginalDocument, current: Document, mode: Mode, expected_revision: int
    ) -> "Guard":
        baseline, working = checked(original.document), checked(current)
        if mode not in {"A", "B"}:
            raise ProtectionError("INVALID_MODIFICATION_MODE")
        if type(expected_revision) is not int or expected_revision != working.revision:
            raise ProtectionError("REVISION_CONFLICT")
        if baseline.revision != 1:
            raise ProtectionError("INVALID_ORIGINAL_BASELINE")
        metadata(baseline, working)
        locked = locked_sections(baseline)
        if not hmac.compare_digest(projection(baseline, locked), projection(working, locked)):
            raise ProtectionError("PROTECTED_CONTENT_CHANGED")
        formatting(baseline, working)
        if mode == "A":
            locked.update(
                s.section_id for s in working.sections if s.section_type == "professional_summary"
            )
        return cls(OriginalDocument(document=baseline), working, mode, frozenset(locked))

    def receipt(self) -> ProtectionCheck:
        return ProtectionCheck(
            document_id=self.current.document_id,
            revision=self.current.revision,
            document_digest=digest(self.current),
            protected_hash=projection(self.current, set(self.locked)),
            mode=self.mode,
        )

    def operations(self, batch: OperationBatch) -> ProtectionCheck:
        batch = checked_batch(batch)
        if (
            batch.document_id != self.current.document_id
            or batch.revision != self.current.revision
            or not hmac.compare_digest(batch.document_digest, digest(self.current))
        ):
            raise ProtectionError("STALE_OPERATION_INTENT")
        index = targets(self.current)
        for operation in batch.operations:
            if isinstance(operation, ContentIntent):
                ids = (operation.target_id, *operation.affected_ids)
                if operation.destination_id is not None:
                    ids += (operation.destination_id,)
                for key in ids:
                    target = index.get(key)
                    if target is None:
                        raise ProtectionError("UNKNOWN_OPERATION_TARGET")
                    if target.owner.section_id in self.locked:
                        raise ProtectionError("PROTECTED_OPERATION")
            else:
                target = index.get(operation.target_id)
                if target is not None:
                    affected = [target]
                elif operation.target_id in self.current.styles:
                    affected = [t for t in index.values() if t.style_id == operation.target_id]
                else:
                    affected = []
                if not affected:
                    raise ProtectionError("UNKNOWN_OPERATION_TARGET")
                for node in affected:
                    if not node.owner.formatting_editable:
                        raise ProtectionError("FORMATTING_LOCKED")
                    old = self.current.styles[node.style_id]
                    new = old.model_copy(update=operation.changes.model_dump(exclude_unset=True))
                    style_delta(old, new)
        return self.receipt()

    def completed(self, candidate: Document) -> ProtectionCheck:
        candidate = checked(candidate)
        if candidate.revision not in {self.current.revision, self.current.revision + 1}:
            raise ProtectionError("REVISION_CONFLICT")
        metadata(self.current, candidate)
        # Compare with current as well as original, retaining server-mode locks added above.
        if not hmac.compare_digest(
            projection(self.current, set(self.locked)), projection(candidate, set(self.locked))
        ):
            raise ProtectionError("PROTECTED_CONTENT_CHANGED")
        formatting(self.current, candidate)
        return self.receipt().model_copy(update={"candidate_digest": digest(candidate)})


def validate_operations(
    original: OriginalDocument, current: Document, batch: OperationBatch, *, mode: Mode
) -> ProtectionCheck:
    batch = checked_batch(batch)
    return Guard.create(original, current, mode, batch.revision).operations(batch)


def validate_completed_document(
    original: OriginalDocument,
    current: Document,
    candidate: Document,
    *,
    mode: Mode,
    expected_revision: int,
) -> ProtectionCheck:
    return Guard.create(original, current, mode, expected_revision).completed(candidate)
