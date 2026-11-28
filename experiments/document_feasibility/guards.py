"""Small independently tested edit authorization and protected-content guards."""

from dataclasses import dataclass, replace

from .models import CDM, DocumentError


@dataclass(frozen=True)
class Edit:
    target: str
    operation: str
    text: str
    revision: int
    baseline_hash: str
    approved: bool = False
    confirmed: bool = False


def protected(document: CDM) -> tuple[tuple[str, str], ...]:
    return tuple((b.id, b.text) for b in document.blocks if b.section not in {"skills", "summary"})


def validate_protected(baseline: CDM, working: CDM) -> None:
    if protected(baseline) != protected(working):
        raise DocumentError("PROTECTED_CONTENT_CHANGED")


def apply_edit(document: CDM, edit: Edit) -> CDM:
    if not edit.approved:
        raise DocumentError("APPROVAL_REQUIRED")
    if edit.revision != document.revision or edit.baseline_hash != document.digest:
        raise DocumentError("STALE_REVISION")
    candidates = [b for b in document.blocks if b.id == edit.target]
    if len(candidates) != 1:
        raise DocumentError("INVALID_TARGET")
    target = candidates[0]
    if target.heading:
        raise DocumentError("PROTECTED_HEADING")
    if edit.operation == "add_skill":
        if target.section != "skills":
            raise DocumentError("PROTECTED_TARGET")
        if not edit.confirmed:
            raise DocumentError("SKILL_CONFIRMATION_REQUIRED")
        if not edit.text.strip() or any(c in edit.text for c in "\r\n,"):
            raise DocumentError("INVALID_SKILL")
        text = f"{target.text}, {edit.text.strip()}"
    elif edit.operation == "replace_summary":
        if target.section != "summary":
            raise DocumentError("PROTECTED_TARGET")
        if not edit.text.strip():
            raise DocumentError("EMPTY_SUMMARY")
        text = edit.text.strip()
    else:
        raise DocumentError("INVALID_OPERATION")
    updated = replace(
        document,
        blocks=tuple(replace(b, text=text) if b.id == target.id else b for b in document.blocks),
        revision=document.revision + 1,
    )
    validate_protected(document, updated)
    return updated
