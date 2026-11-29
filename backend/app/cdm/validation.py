import json
from collections.abc import Iterator, Mapping
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from pydantic_core import PydanticCustomError

MAX_BYTES = 10 * 1024 * 1024
MAX_NODES = 10_000
MAX_DEPTH = 64


def check_budget(value: Any) -> None:
    stack = [(value, 0)]
    nodes = 0
    size = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if nodes > MAX_NODES or depth > MAX_DEPTH:
            raise PydanticCustomError("document_limit", "CDM exceeds structural limits")
        if isinstance(item, BaseModel):
            item = item.model_dump(mode="python")
        if isinstance(item, Mapping):
            if any(not isinstance(k, str) for k in item):
                raise ValueError("Document keys must be strings")
            size += sum(len(k.encode("utf-8")) for k in item)
            if nodes + len(stack) + len(item) > MAX_NODES:
                raise PydanticCustomError("document_limit", "CDM exceeds structural limits")
            stack.extend((v, depth + 1) for v in item.values())
        elif isinstance(item, (list, tuple)):
            if nodes + len(stack) + len(item) > MAX_NODES:
                raise PydanticCustomError("document_limit", "CDM exceeds structural limits")
            stack.extend((v, depth + 1) for v in item)
        elif isinstance(item, str):
            size += len(item.encode("utf-8"))
        elif isinstance(item, (set, frozenset)):
            raise ValueError("Document collections must be ordered")
        elif item is not None and type(item) not in {bool, int, float, UUID}:
            raise ValueError("Document values must be JSON-compatible")
        if size > MAX_BYTES:
            raise PydanticCustomError("document_limit", "CDM exceeds byte limits")


def check_wire_budget(document: BaseModel) -> None:
    size = 0
    encoder = json.JSONEncoder(
        ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    for chunk in encoder.iterencode(document.model_dump(mode="json")):
        size += len(chunk.encode("utf-8"))
        if size > MAX_BYTES:
            raise PydanticCustomError("document_limit", "CDM exceeds byte limits")


def models_in(value: BaseModel) -> Iterator[BaseModel]:
    stack: list[Any] = [value]
    while stack:
        node = stack.pop()
        if isinstance(node, BaseModel):
            yield node
            stack.extend(getattr(node, name) for name in type(node).model_fields)
        elif isinstance(node, Mapping):
            stack.extend(node.values())
        elif isinstance(node, tuple):
            stack.extend(node)


def validate_references(document: Any) -> None:
    from app.cdm.models import (
        Column,
        DocumentWarning,
        Evidence,
        ImageAsset,
        ImageBlock,
        Link,
        ListBlock,
        ListItem,
        PageBreak,
        Paragraph,
        Section,
        SectionBreak,
        SkillCategory,
        SourceReference,
        Table,
        TableCell,
        TableRow,
        TextRun,
    )

    declarations = {
        Column: "column_id",
        Evidence: "evidence_id",
        ImageAsset: "asset_id",
        Section: "section_id",
        SkillCategory: "category_id",
        TextRun: "run_id",
        TableCell: "cell_id",
        TableRow: "row_id",
        ListItem: "item_id",
        Paragraph: "block_id",
        Table: "block_id",
        ListBlock: "block_id",
        ImageBlock: "block_id",
        PageBreak: "block_id",
        SectionBreak: "block_id",
    }
    identifiers = set(document.styles)
    nodes = list(models_in(document))
    for node in nodes:
        attribute = declarations.get(type(node))
        if attribute is not None:
            identifier = getattr(node, attribute)
            if identifier in identifiers:
                raise PydanticCustomError("duplicate_id", "Document IDs must be globally unique")
            identifiers.add(identifier)
    evidence = {e.evidence_id for e in document.evidence}
    assets = {a.asset_id for a in document.assets}
    sections = {s.section_id for s in document.sections}
    positions = {s.section_id: i for i, s in enumerate(document.sections)}
    for i, section in enumerate(document.sections):
        for node in models_in(section):
            if (
                isinstance(node, SectionBreak)
                and node.target_section_id in positions
                and (positions[node.target_section_id] <= i)
            ):
                raise ValueError("Section boundaries must target a subsequent section")
    anchors = {
        getattr(n, declarations[type(n)])
        for n in nodes
        if type(n) in declarations and not isinstance(n, (Column, Evidence, ImageAsset))
    }
    locked = document.protection.additional_locked_section_ids
    if len(set(locked)) != len(locked) or not set(locked) <= sections:
        raise ValueError("Additional protection refers to invalid sections")
    if document.default_style_ref not in document.styles:
        raise ValueError("Default style reference is missing")
    for node in nodes:
        style = getattr(node, "style_ref", None)
        if style is not None and style not in document.styles:
            raise ValueError("Style reference is missing")
        refs = getattr(node, "evidence_ids", ())
        if len(set(refs)) != len(refs) or not set(refs) <= evidence:
            raise ValueError("Evidence reference is missing or duplicated")
        if isinstance(node, ImageBlock) and node.asset_id not in assets:
            raise ValueError("Image asset reference is missing")
        if isinstance(node, Link) and node.target_id is not None and node.target_id not in anchors:
            raise ValueError("Internal link target is missing")
        if (
            isinstance(node, SectionBreak)
            and node.target_section_id is not None
            and node.target_section_id not in sections
        ):
            raise ValueError("Section break target is missing")
        if (
            isinstance(node, DocumentWarning)
            and node.target_id is not None
            and node.target_id not in identifiers
        ):
            raise ValueError("Warning target is missing")
        if isinstance(node, SourceReference):
            if document.source_format == "pdf" and (node.page is None or node.part is not None):
                raise ValueError("PDF source references require page locations")
            if document.source_format == "docx" and node.part is None:
                raise ValueError("DOCX source references require package locations")
            if node.page is not None:
                if node.page > len(document.layout.pages):
                    raise ValueError("Source page does not exist")
                page = document.layout.pages[node.page - 1]
                if node.bbox and (node.bbox.x1 > page.width_pt or node.bbox.y1 > page.height_pt):
                    raise ValueError("Source box exceeds page dimensions")
                if node.column_id is not None and node.column_id not in {
                    c.column_id for c in page.columns
                }:
                    raise ValueError("Source column is not on the referenced page")
    codes = {w.code for w in document.warnings}
    if document.source_format == "pdf" and not document.layout.page_count_verified:
        raise ValueError("PDF page count must be verified")
    if (
        document.source_format == "docx"
        and not document.layout.page_count_verified
        and "DOCX_PAGE_COUNT_UNVERIFIED" not in codes
    ):
        raise ValueError("Unverified DOCX pagination requires an explicit warning")
    if document.layout_status == "unsupported" and "UNSUPPORTED_LAYOUT" not in codes:
        raise ValueError("Unsupported layout requires an explicit warning")
    if document.layout_status == "unassessed" and "LAYOUT_REVIEW_REQUIRED" not in codes:
        raise ValueError("Unassessed layout requires an explicit warning")
    if (
        any(s.font_family is None or s.font_size_pt is None for s in document.styles.values())
        and "FONT_UNAVAILABLE" not in codes
    ):
        raise ValueError("Unknown fonts require an explicit warning")
