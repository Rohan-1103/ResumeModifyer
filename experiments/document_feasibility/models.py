"""Immutable, experiment-local CDM. Not the production U05 schema."""

import json
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from pathlib import Path


class DocumentError(ValueError):
    """Actionable experiment failure reason."""


@dataclass(frozen=True)
class Limits:
    file_bytes: int = 10 * 1024 * 1024
    pages: int = 10
    zip_entries: int = 1000
    expanded_bytes: int = 50 * 1024 * 1024
    expansion_ratio: int = 100
    timeout_seconds: int = 60


DEFAULT_LIMITS = Limits()


@dataclass(frozen=True)
class Block:
    id: str
    text: str
    section: str
    page: int
    x: float
    y: float
    width: float
    height: float
    font: str = "Arial"
    size: float = 11
    bold: bool = False
    color: str = "000000"
    heading: bool = False
    anchor: str = ""


@dataclass(frozen=True)
class Page:
    width: float
    height: float
    columns: int = 1
    margins: tuple[float, float, float, float] = (36, 36, 36, 36)


@dataclass(frozen=True)
class CDM:
    source: str
    source_hash: str
    source_format: str
    pages: tuple[Page, ...]
    blocks: tuple[Block, ...]
    revision: int = 1
    warnings: tuple[str, ...] = ()
    schema_version: str = "u00-1"

    @property
    def digest(self) -> str:
        return sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()

    @property
    def text(self) -> tuple[str, ...]:
        return tuple(b.text for b in self.blocks)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "CDM":
        data = json.loads(path.read_text(encoding="utf-8"))
        data["pages"] = tuple(Page(**(p | {"margins": tuple(p["margins"])})) for p in data["pages"])
        data["blocks"] = tuple(Block(**b) for b in data["blocks"])
        data["warnings"] = tuple(data["warnings"])
        return cls(**data)


@dataclass(frozen=True)
class Extraction:
    status: str
    reasons: tuple[str, ...]
    document: CDM | None = None

    def require(self) -> CDM:
        if self.status != "supported" or self.document is None:
            raise DocumentError(
                ", ".join(self.reasons) or "INVALID_DOCUMENT: no supported document"
            )
        return self.document


HEADINGS = {
    "professional summary": "summary",
    "summary": "summary",
    "profile": "summary",
    "technical skills": "skills",
    "skills": "skills",
    "experience": "experience",
    "work experience": "experience",
    "education": "education",
    "projects": "projects",
    "certifications": "certifications",
}


def classify(blocks: list[Block]) -> tuple[Block, ...]:
    section = "unknown"
    result = []
    for block in blocks:
        heading_section = HEADINGS.get(block.text.strip().casefold())
        if heading_section:
            section = heading_section
        result.append(replace(block, section=section, heading=heading_section is not None))
    return tuple(result)


def read_source(path: Path, limits: Limits) -> bytes:
    if path.stat().st_size > limits.file_bytes:
        raise DocumentError("LIMIT_EXCEEDED: file exceeds configured byte limit")
    return path.read_bytes()
