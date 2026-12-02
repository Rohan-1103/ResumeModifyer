from app.cdm.baseline import OriginalDocument
from app.cdm.codec import document_data, load_document
from app.protection.contracts import OperationBatch
from app.protection.service import validate_completed_document
from app.sections.service import digest


def candidate_text(document, identity, value):
    data = document_data(document)

    def walk(node):
        if isinstance(node, dict):
            if node.get("block_id") == identity:
                node.update(text=value, runs=[])
            for child in node.values():
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(data)
    return load_document(data)


def batch(document, *operations):
    return OperationBatch(
        document_id=document.document_id,
        revision=document.revision,
        document_digest=digest(document),
        operations=operations,
    )


def check(document, candidate, mode="B"):
    return validate_completed_document(
        OriginalDocument(document=document),
        document,
        candidate,
        mode=mode,
        expected_revision=document.revision,
    )
