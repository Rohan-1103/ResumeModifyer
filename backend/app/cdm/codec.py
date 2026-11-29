import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from pydantic_core import PydanticCustomError, PydanticSerializationError

from app.cdm.models import Document
from app.cdm.validation import MAX_BYTES, check_budget


@dataclass(frozen=True)
class ValidationIssue:
    path: tuple[str | int, ...]
    code: str


class CDMValidationError(ValueError):
    def __init__(self, code: str = "INVALID_CDM", issues: tuple[ValidationIssue, ...] = ()) -> None:
        self.code = code
        self.issues = issues
        super().__init__(code)


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CDMValidationError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def reject_constant(_value: str) -> None:
    raise CDMValidationError("INVALID_CDM")


def load_document(value: str | bytes | dict[str, Any]) -> Document:
    try:
        if isinstance(value, (str, bytes)):
            encoded = value.encode("utf-8") if isinstance(value, str) else value
            if len(encoded) > MAX_BYTES:
                raise CDMValidationError("CDM_LIMIT_EXCEEDED")
            value = json.loads(
                encoded.decode("utf-8"),
                object_pairs_hook=unique_object,
                parse_constant=reject_constant,
            )
        check_budget(value)
        if not isinstance(value, dict):
            raise CDMValidationError()
        return Document.model_validate(value)
    except ValidationError as exc:
        errors = exc.errors(include_input=False, include_context=False, include_url=False)
        code = (
            "UNSUPPORTED_SCHEMA_VERSION"
            if any(e["type"] == "unsupported_schema_version" for e in errors)
            else (
                "CDM_LIMIT_EXCEEDED"
                if any(e["type"] == "document_limit" for e in errors)
                else "INVALID_CDM"
            )
        )
        # No raw input, arbitrary mapping keys, context or validator messages escape this boundary.
        known = {
            "schema_version",
            "document_id",
            "source_format",
            "source_sha256",
            "revision",
            "layout",
            "pages",
            "styles",
            "sections",
            "blocks",
            "runs",
            "rows",
            "cells",
            "items",
            "categories",
            "evidence",
            "assets",
            "protection",
            "warnings",
        }
        issues = tuple(
            ValidationIssue(
                tuple(x if isinstance(x, int) or x in known else "<field>" for x in e["loc"]),
                e["type"],
            )
            for e in errors[:20]
        )
        raise CDMValidationError(code, issues) from None
    except CDMValidationError:
        raise
    except PydanticCustomError:
        raise CDMValidationError("CDM_LIMIT_EXCEEDED") from None
    except RecursionError:
        raise CDMValidationError("CDM_LIMIT_EXCEEDED") from None
    except (ValueError, TypeError, UnicodeError):
        raise CDMValidationError() from None


def document_data(document: Document) -> dict[str, Any]:
    try:
        data = document.model_dump(mode="json", warnings=False)
        return load_document(data).model_dump(mode="json")
    except (PydanticSerializationError, RecursionError):
        raise CDMValidationError() from None


def dump_document(document: Document) -> str:
    return json.dumps(
        document_data(document),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
