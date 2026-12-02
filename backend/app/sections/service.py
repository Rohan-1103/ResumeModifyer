"""Deterministic, read-only section identification over validated CDM values."""

import hashlib
import re
from dataclasses import dataclass
from statistics import median
from typing import Any, get_args
from uuid import uuid5

from app.cdm.codec import document_data, dump_document, load_document
from app.cdm.models import Block, Document, ListBlock, Paragraph, Section, SectionType, Table
from app.sections.aliases import ALIASES, AMBIGUOUS, CATEGORY_ALIASES, normalize_heading
from app.sections.contracts import (
    Category,
    ClassificationRequest,
    Presence,
    SectionAnalysis,
    SectionAnnotation,
    TextSlice,
)

PROTECTED_TYPES = {"experience", "education", "projects", "certifications", "additional", "header"}
EDITABLE_TYPES = {"professional_summary", "technical_skills"}
DATE_RANGE = re.compile(
    r"\b(?:19|20)\d{2}\s*(?:[-–—]|to)\s*"
    r"(?:(?:(?:[A-Za-z]{3,9}\.?\s+)|(?:\d{1,2}[/.-]))?(?:19|20)\d{2}|present|current)\b",
    re.I,
)


class SectionAnalysisConflict(ValueError):
    pass


@dataclass
class AnnotationBudget:
    remaining_values: int = 2000


@dataclass(frozen=True)
class Leaf:
    block: Block
    source_section: Section
    scope: tuple[str, ...]
    containers: tuple[str, ...]
    in_list: bool
    excluded: bool


def leaves(document: Document) -> list[Leaf]:
    output = []

    def walk(
        blocks: tuple[Block, ...],
        section: Section,
        scope: tuple[str, ...],
        containers: tuple[str, ...] = (),
        in_list: bool = False,
    ) -> None:
        excluded = section.section_type == "header" or (
            document.source_format == "docx"
            and section.source_reference is not None
            and section.source_reference.part != "word/document.xml"
        )
        for block in blocks:
            if isinstance(block, Table):
                for row in block.rows:
                    for cell in row.cells:
                        domain = (
                            (*scope, block.block_id)
                            if len(block.column_widths_pt) == 1
                            else (*scope, block.block_id, cell.cell_id)
                        )
                        walk(
                            cell.blocks,
                            section,
                            domain,
                            (*containers, block.block_id, row.row_id, cell.cell_id),
                            in_list,
                        )
            elif isinstance(block, ListBlock):
                for item in block.items:
                    walk(
                        item.blocks,
                        section,
                        scope,
                        (*containers, block.block_id, item.item_id),
                        True,
                    )
            else:
                output.append(Leaf(block, section, scope, containers, in_list, excluded))

    for section in document.sections:
        story = section.section_type == "header" or (
            document.source_format == "docx"
            and section.source_reference is not None
            and section.source_reference.part != "word/document.xml"
        )
        scope = (section.section_id,) if story else ("body",)
        walk(section.blocks, section, scope)
    return output


def digest(document: Document) -> str:
    return hashlib.sha256(dump_document(document).encode("utf-8")).hexdigest()


def identity(document: Document, kind: str, *parts: str) -> str:
    return f"{kind}_{uuid5(document.document_id, ':'.join(parts)).hex}"


def prominent(leaf: Leaf, document: Document, body_size: float) -> bool:
    paragraph = leaf.block
    if not isinstance(paragraph, Paragraph):
        return False
    refs = [
        r.style_ref or paragraph.style_ref or document.default_style_ref
        for r in paragraph.runs
        if r.text.strip()
    ]
    if not refs:
        refs = [paragraph.style_ref or document.default_style_ref]
    styles = [document.styles[r] for r in refs]
    return all(s.font_weight is not None and s.font_weight >= 600 for s in styles) or any(
        s.font_size_pt is not None and s.font_size_pt >= body_size * 1.2 for s in styles
    )


def heading(
    leaf: Leaf, document: Document, body_size: float
) -> tuple[tuple[SectionType, ...], bool]:
    block = leaf.block
    if not isinstance(block, Paragraph) or leaf.in_list or leaf.excluded:
        return (), False
    text = block.text or ""
    label = normalize_heading(text)
    if not label or len(text) > 80 or "\n" in text or any(r.link for r in block.runs):
        return (), False
    if label in ALIASES:
        return (ALIASES[label],), True
    if label in AMBIGUOUS:
        return AMBIGUOUS[label], True
    # Unknown typography only suggests boundaries; names/URLs/prose never become editable.
    short = len(label.split()) <= 6 and not re.search(r"[.@|,;!?\d]", label)
    return (), short and prominent(leaf, document, body_size)


def at_risky_position(leaf: Leaf, document: Document) -> bool:
    reference = leaf.block.source_reference
    if reference is None or reference.page is None or reference.bbox is None:
        return False
    page = document.layout.pages[reference.page - 1]
    return reference.bbox.y0 < page.height_pt * 0.02 or reference.bbox.y1 > page.height_pt * 0.98


def slices(block: Paragraph, start: int, budget: AnnotationBudget) -> tuple[TextSlice, ...]:
    text = block.text or ""
    result = []
    for match in re.finditer(r"[^,;•]+", text[start:]):
        raw = match.group()
        value = raw.strip()
        if value:
            if budget.remaining_values <= 0:
                raise ValueError("SECTION_ANALYSIS_LIMIT")
            budget.remaining_values -= 1
            offset = start + match.start() + len(raw) - len(raw.lstrip())
            result.append(
                TextSlice(
                    block_id=block.block_id, start=offset, end=offset + len(value), text=value
                )
            )
    return tuple(result)


def categories(
    document: Document, group: dict[str, Any], by_id: dict[str, Leaf], budget: AnnotationBudget
) -> tuple[Category, ...]:
    if group["kind"] != "technical_skills" or group["reasons"] - {"UNVERIFIED_SOURCE"}:
        return ()
    result: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for block_id in group["members"]:
        block = by_id[block_id].block
        if not isinstance(block, Paragraph) or block_id == group["heading"]:
            continue
        text = block.text or ""
        delimiter = re.search(r"[:：]", text)
        end = delimiter.start() if delimiter else len(text)
        raw = text[:end]
        normalized = normalize_heading(raw)
        if normalized in CATEGORY_ALIASES and len(raw) <= 80:
            name = raw.strip()
            offset = len(raw) - len(raw.lstrip())
            current = dict(
                category_id=identity(document, "subcategory", block_id),
                kind=CATEGORY_ALIASES[normalized],
                original_name=name,
                heading=TextSlice(
                    block_id=block_id, start=offset, end=offset + len(name), text=name
                ),
                values=list(slices(block, delimiter.end(), budget)) if delimiter else [],
            )
            result.append(current)
        elif current is not None:
            current["values"].extend(slices(block, 0, budget))
    return tuple(Category(**{**r, "values": tuple(r["values"])}) for r in result)


def identify_sections(document: Document) -> SectionAnalysis:
    source = load_document(document_data(document))
    nodes = leaves(source)
    if len(nodes) > 2000:
        raise ValueError("SECTION_ANALYSIS_LIMIT")
    sizes = []
    for node in nodes:
        if isinstance(node.block, Paragraph):
            refs = [
                (r.style_ref or node.block.style_ref or source.default_style_ref, len(r.text))
                for r in node.block.runs
            ]
            if not refs:
                refs = [
                    (node.block.style_ref or source.default_style_ref, len(node.block.text or ""))
                ]
            for ref, length in refs:
                size = source.styles[ref].font_size_pt
                if size is not None:
                    sizes.extend([size] * min(length, 200))
    body_size = median(sizes) if sizes else 11.0
    groups: list[dict[str, Any]] = []
    states: dict[tuple[str, ...], dict[str, Any]] = {}
    protected_containers: set[str] = set()
    body_protected = False
    unverified = source.extraction_confidence < 0.85 or any(
        w.code in {"LOW_CONFIDENCE", "UNSUPPORTED_LAYOUT", "FONT_UNAVAILABLE"}
        for w in source.warnings
    )

    def new_group(
        node: Leaf,
        kind: SectionType,
        choices: tuple[SectionType, ...] = (),
        is_heading: bool = False,
        reasons: set[str] | None = None,
    ) -> dict[str, Any]:
        item: dict[str, Any] = dict(
            id=identity(source, "section", node.block.block_id, *node.scope),
            kind=kind,
            proposed=choices,
            heading=node.block.block_id if is_heading else None,
            label=(node.block.text or "")
            if is_heading and isinstance(node.block, Paragraph)
            else "",
            members=[],
            scope=node.scope,
            reference=node.block.source_reference,
            reasons=set(reasons or ()),
        )
        if unverified:
            item["reasons"].add("UNVERIFIED_SOURCE")
        groups.append(item)
        return item

    for node in nodes:
        state = states.get(node.scope)
        declared = node.source_section.section_type
        if state is None:
            inherited = (
                states.get(("body",)) if node.scope != ("body",) and not node.excluded else None
            )
            initial = (
                declared
                if declared != "unknown"
                else inherited["group"]["kind"]
                if inherited
                else "unknown"
            )
            state = dict(
                group=new_group(node, initial),
                locked=body_protected
                or initial in PROTECTED_TYPES
                or bool(inherited and inherited["locked"])
                or any(c in protected_containers for c in node.containers),
                source_section=node.source_section.section_id,
            )
            states[node.scope] = state
        elif state["source_section"] != node.source_section.section_id and declared != "unknown":
            state["group"] = new_group(node, declared)
            state["locked"] = body_protected or declared in PROTECTED_TYPES
        state["source_section"] = node.source_section.section_id
        current = state["group"]
        choices, boundary = heading(node, source, body_size)
        text = node.block.text or "" if isinstance(node.block, Paragraph) else ""
        # Category labels within skills belong to their enclosing section.
        category_label = normalize_heading(re.split(r"[:：]", text, maxsplit=1)[0])
        if current["kind"] == "technical_skills" and category_label in CATEGORY_ALIASES:
            boundary = False
        if state["locked"] and boundary and not choices:
            boundary = False
        if boundary:
            reasons: set[str] = set()
            kind: SectionType = choices[0] if len(choices) == 1 else "unknown"
            if not choices:
                reasons.add("UNKNOWN_HEADING")
            elif len(choices) > 1:
                reasons.add("AMBIGUOUS_HEADING")
            if any(k in EDITABLE_TYPES for k in choices) and (
                state["locked"] or declared in PROTECTED_TYPES
            ):
                reasons.add("PROTECTED_CONTEXT")
                kind = declared if declared in PROTECTED_TYPES else "unknown"
            if at_risky_position(node, source):
                reasons.add("POSITION_REVIEW")
                if kind in EDITABLE_TYPES:
                    kind = "unknown"
            if not current["members"]:
                groups.remove(current)
            state["group"] = new_group(node, kind, choices, True, reasons)
            current = state["group"]
            state["locked"] = state["locked"] or kind in PROTECTED_TYPES
        current["members"].append(node.block.block_id)
        if (
            current["kind"] in EDITABLE_TYPES
            and node.block.block_id != current["heading"]
            and DATE_RANGE.search(text)
        ):
            current["proposed"] = (current["kind"],)
            current["kind"] = "unknown"
            current["reasons"].add("EXPERIENCE_EVIDENCE")
            state["locked"] = True
        if state["locked"]:
            protected_containers.update(node.containers)
            if not node.excluded:
                body_protected = True
            parent = states.get(("body",))
            if node.scope != ("body",) and not node.excluded and parent is not None:
                parent["locked"] = True
                parent_group = parent["group"]
                if parent_group["kind"] in EDITABLE_TYPES:
                    parent_group["proposed"] = (parent_group["kind"],)
                    parent_group["kind"] = "unknown"
                    parent_group["reasons"].add("PROTECTED_CONTEXT")

    # Declared empty/category-only sections are meaningful metadata, not fabricated text.
    covered_source = {n.source_section.section_id for n in nodes}
    for section in source.sections:
        if section.section_id not in covered_source:
            groups.append(
                dict(
                    id=identity(source, "section", section.section_id),
                    kind=section.section_type,
                    proposed=(),
                    label=section.original_heading,
                    heading=None,
                    members=[],
                    scope=(section.section_id,),
                    reference=section.source_reference,
                    reasons={"EMPTY_SECTION"} if not section.categories else set(),
                )
            )
    by_id = {n.block.block_id: n for n in nodes}
    for group in groups:
        if group["heading"] is not None and all(
            m == group["heading"]
            or not isinstance(by_id[m].block, Paragraph)
            or not paragraph_text(by_id[m].block).strip()
            for m in group["members"]
        ):
            group["reasons"].add("EMPTY_SECTION")
    if len(groups) > 500:
        raise ValueError("SECTION_ANALYSIS_LIMIT")
    budget = AnnotationBudget()
    annotations = tuple(
        SectionAnnotation(
            section_id=g["id"],
            section_type=g["kind"],
            proposed_types=g["proposed"],
            original_heading=g["label"],
            heading_block_id=g["heading"],
            member_ids=tuple(g["members"]),
            scope=g["scope"],
            source_reference=g["reference"],
            requires_review=bool(g["reasons"]),
            reasons=tuple(sorted(g["reasons"])),
            categories=categories(source, g, by_id, budget),
        )
        for g in groups
    )
    fingerprint = digest(source)
    requests = tuple(
        ClassificationRequest(
            request_id=identity(source, "classification", a.section_id),
            section_id=a.section_id,
            heading_block_id=a.heading_block_id,
            allowed_types=a.proposed_types or ("unknown",),
            allowlisted_heading=normalize_heading(a.original_heading)
            if normalize_heading(a.original_heading) in AMBIGUOUS
            else None,
            reasons=a.reasons,
            source_digest=fingerprint,
            revision=source.revision,
        )
        for a in annotations
        if a.requires_review and a.heading_block_id is not None
    )
    presence = tuple(
        Presence(
            section_type=kind,
            status="present"
            if any(a.section_type == kind and not a.requires_review for a in annotations)
            else "ambiguous"
            if any(a.section_type == kind or kind in a.proposed_types for a in annotations)
            else "absent",
        )
        for kind in get_args(SectionType)
        if kind != "unknown"
    )
    return SectionAnalysis(
        document_id=source.document_id,
        source_sha256=source.source_sha256,
        revision=source.revision,
        document_digest=fingerprint,
        source_order=tuple(n.block.block_id for n in nodes),
        sections=annotations,
        presence=presence,
        retained_categories=tuple(c for s in source.sections for c in s.categories),
        classification_requests=requests,
    )


def validate_analysis(document: Document, analysis: SectionAnalysis) -> None:
    source = load_document(document_data(document))
    # Recompute the deterministic annotation; identity-only checks cannot detect forged labels.
    expected = identify_sections(source)
    if analysis != expected:
        raise SectionAnalysisConflict("STALE_OR_INVALID_SECTION_ANALYSIS")


def paragraph_text(block: Block) -> str:
    return (block.text or "") if isinstance(block, Paragraph) else ""
