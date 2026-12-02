import hashlib
import json
from typing import Any
from uuid import UUID, uuid5

from pydantic import model_validator

from app.cdm.codec import CDMValidationError, document_data, dump_document, load_document
from app.cdm.models import (
    Block,
    Document,
    FrozenModel,
    ImageBlock,
    ListBlock,
    Paragraph,
    SectionBreak,
    SourceReference,
    Table,
)


def block_content(block: Block, assets: dict[str, Any]) -> dict[str, Any]:
    value: dict[str, Any] = {"id": block.block_id, "type": block.type}
    if isinstance(block, Paragraph):
        links: list[dict[str, Any]] = []
        offset = 0
        for run in block.runs:
            end = offset + len(run.text)
            if run.link:
                destination = run.link.model_dump(mode="json")
                if links and links[-1]["end"] == offset and links[-1]["link"] == destination:
                    links[-1]["end"] = end
                else:
                    links.append({"start": offset, "end": end, "link": destination})
            offset = end
        value.update(text=block.text, links=links)
    elif isinstance(block, Table):
        value["rows"] = [
            {
                "id": row.row_id,
                "cells": [
                    {
                        "id": c.cell_id,
                        "column": c.column,
                        "row_span": c.row_span,
                        "column_span": c.column_span,
                        "blocks": [block_content(b, assets) for b in c.blocks],
                    }
                    for c in row.cells
                ],
            }
            for row in block.rows
        ]
    elif isinstance(block, ListBlock):
        value.update(
            ordered=block.ordered,
            start=block.start,
            items=[
                {"id": i.item_id, "blocks": [block_content(b, assets) for b in i.blocks]}
                for i in block.items
            ],
        )
    elif isinstance(block, ImageBlock):
        value.update(asset=assets[block.asset_id], alt_text=block.alt_text)
    elif isinstance(block, SectionBreak):
        value.update(break_kind=block.break_kind, target_section_id=block.target_section_id)
    return value


def canonical_protected_content(document: Document) -> str:
    validated = load_document(document_data(document))
    assets = {a.asset_id: a.model_dump(mode="json") for a in validated.assets}
    extra = set(validated.protection.additional_locked_section_ids)
    content = [
        {
            "id": s.section_id,
            "type": s.section_type,
            "heading": s.original_heading,
            "blocks": [block_content(b, assets) for b in s.blocks],
            "categories": [
                {"id": c.category_id, "name": c.name, "skills": c.skills} for c in s.categories
            ],
        }
        for s in validated.sections
        if s.content_protected or s.section_id in extra
    ]
    return json.dumps(
        {"policy": "1.0", "sections": content},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def protected_digest(document: Document) -> str:
    return hashlib.sha256(canonical_protected_content(document).encode("utf-8")).hexdigest()


class OriginalDocument(FrozenModel):
    document: Document

    @model_validator(mode="after")
    def initial_revision(self) -> "OriginalDocument":
        if self.document.revision != 1:
            raise ValueError("Original baseline must have revision one")
        return self

    @property
    def canonical_json(self) -> str:
        return dump_document(self.document)

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.canonical_json.encode("utf-8")).hexdigest()

    @property
    def protected_hash(self) -> str:
        return protected_digest(self.document)

    def working_copy(self) -> Document:
        return load_document(self.canonical_json)


class CDMRevisionConflict(ValueError):
    pass


def advance_revision(document: Document, expected_revision: int) -> Document:
    data = document_data(document)
    if type(expected_revision) is not int or expected_revision != document.revision:
        raise CDMRevisionConflict("REVISION_CONFLICT")
    if expected_revision == 2_147_483_647:
        raise CDMValidationError("REVISION_LIMIT_EXCEEDED")
    data["revision"] = expected_revision + 1
    return load_document(data)


def stable_node_id(
    document_id: UUID, kind: str, reference: SourceReference, ordinal: int = 0
) -> str:
    import re

    if (
        re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}", kind) is None
        or type(ordinal) is not int
        or ordinal < 0
    ):
        raise CDMValidationError("INVALID_SOURCE_ID")
    source = json.dumps(
        reference.model_dump(mode="json", exclude={"confidence"}),
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"{kind}_{uuid5(document_id, f'{kind}:{ordinal}:{source}').hex}"
