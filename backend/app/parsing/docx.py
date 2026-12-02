"""Native DOCX producer. Run untrusted input through the bounded process service."""

from hashlib import sha256
from io import BytesIO
from typing import Any
from uuid import UUID
from zipfile import ZipFile

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from docx import Document as NativeDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pydantic import ValidationError

from app.cdm.baseline import stable_node_id
from app.cdm.models import (
    Block,
    BoundingBox,
    Column,
    Document,
    DocumentWarning,
    Evidence,
    Layout,
    Link,
    ListBlock,
    ListItem,
    Margins,
    Page,
    PageBreak,
    Paragraph,
    Section,
    SectionBreak,
    SourceReference,
    Style,
    Table,
    TableCell,
    TableRow,
    TextRun,
)
from app.parsing.docx_contracts import (
    DOCXLimits,
    DOCXParseResult,
    DocxReason,
    NativeSection,
    Numbering,
    StoryBinding,
)
from app.parsing.docx_styles import Styles, enabled, value
from app.uploads.worker import inspect_docx_bytes

DEFAULT_LIMITS = DOCXLimits()


class ResourceLimit(Exception):
    pass


class UnsafeDocument(Exception):
    pass


def children(node: Any) -> list[Any]:
    return [n for n in node if isinstance(n.tag, str)]


def safe_xml(content: bytes) -> Any:
    root = ElementTree.fromstring(content, forbid_dtd=True)
    stack = [(root, 0)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if depth > 64 or count > 100_000:
            raise ResourceLimit
        if node.tag in {qn("w:altChunk"), qn("w:object")}:
            raise UnsafeDocument
        if node.tag == qn("w:p"):
            instruction = (
                "".join(n.text or "" for n in node.iter(qn("w:instrText"))).strip().upper()
            )
            if instruction.split(" ", 1)[0] in {"DDE", "DDEAUTO", "INCLUDETEXT", "INCLUDEPICTURE"}:
                raise UnsafeDocument
        if node.tag == qn("w:fldSimple"):
            instruction = node.get(qn("w:instr"), "").strip().upper()
            if instruction.split(" ", 1)[0] in {"DDE", "DDEAUTO", "INCLUDETEXT", "INCLUDEPICTURE"}:
                raise UnsafeDocument
        stack.extend((child, depth + 1) for child in node)
    return root


class Producer:
    def __init__(self, content: bytes, identity: UUID, limits: DOCXLimits) -> None:
        # U04 has already checked actual archive expansion, names, CRC and relationship safety.
        with ZipFile(BytesIO(content)) as package:
            types = safe_xml(package.read("[Content_Types].xml"))
            defaults = {
                n.get("Extension"): n.get("ContentType", "")
                for n in types
                if n.tag.endswith("Default")
            }
            overrides = {
                n.get("PartName", "").lstrip("/"): n.get("ContentType", "")
                for n in types
                if n.tag.endswith("Override")
            }
            self.xml = {}
            for name in package.namelist():
                mime = overrides.get(name, defaults.get(name.rsplit(".", 1)[-1], ""))
                if not name.endswith("/") and (
                    "xml" in mime or name.lower().endswith((".xml", ".rels"))
                ):
                    self.xml[name] = safe_xml(package.read(name))
        self.document = NativeDocument(BytesIO(content))
        self.identity, self.limits = identity, limits
        self.reasons: set[DocxReason] = set()
        theme = next(
            (
                self.xml.get(str(r.target_part.partname).lstrip("/"))
                for r in self.document.part.rels.values()
                if r.reltype.endswith("/theme") and not r.is_external
            ),
            None,
        )
        style_root = next(
            (
                r.target_part.element
                for r in self.document.part.rels.values()
                if r.reltype.endswith("/styles") and not r.is_external
            ),
            None,
        )
        if style_root is None:
            style_root = OxmlElement("w:styles")
        self.styles = Styles(style_root, theme, self.reasons)
        self.registry: dict[str, Style] = {}
        self.evidence: list[Evidence] = []
        self.paths: dict[Any, SourceReference] = {}
        self.serial = self.characters = self.paragraph_count = 0
        self.numbering: list[Numbering] = []
        self.counters: dict[tuple[str, int], int] = {}
        self.stories: dict[str, Section] = {}
        self.part_objects = {
            str(part.partname).lstrip("/"): part for part in self.document.part.package.parts
        }
        for part in self.part_objects.values():
            root = getattr(part, "element", None)
            if root is None:
                continue
            name = str(part.partname).lstrip("/")
            stack: list[tuple[Any, tuple[int, ...]]] = [(root, ())]
            while stack:
                node, path = stack.pop()
                self.paths[node] = SourceReference(part=name, node_path=path)
                stack.extend((child, (*path, i)) for i, child in enumerate(children(node)))
        self.number_root = next(
            (
                self.xml.get(str(r.target_part.partname).lstrip("/"))
                for r in self.document.part.rels.values()
                if r.reltype.endswith("/numbering") and not r.is_external
            ),
            None,
        )

    def identifier(self, kind: str, node: Any) -> str:
        self.serial += 1
        return stable_node_id(self.identity, kind, self.paths[node], self.serial)

    def provenance(self, node: Any) -> dict[str, Any]:
        reference = self.paths[node]
        identity = self.identifier("evidence", node)
        self.evidence.append(
            Evidence(evidence_id=identity, kind="source", source_reference=reference)
        )
        return {"source_reference": reference, "evidence_ids": (identity,)}

    def style_ref(self, paragraph: Any, run: Any = None) -> str:
        style = self.styles.style(paragraph, run)
        reference = next((k for k, v in self.registry.items() if v == style), None)
        if reference is None:
            reference = "body" if not self.registry else f"style_{len(self.registry)}"
            self.registry[reference] = style
        return reference

    def link(self, node: Any) -> Link | None:
        rid = node.get(qn("r:id"))
        if not rid:
            self.reasons.add("UNSAFE_LINK")
            return None
        part_name = self.paths[node].part
        assert part_name is not None
        part = self.part_objects[part_name]
        relationship = part.rels.get(rid)
        if (
            relationship is None
            or not relationship.is_external
            or not relationship.reltype.endswith("/hyperlink")
        ):
            self.reasons.add("UNSAFE_LINK")
            return None
        try:
            return Link(url=relationship.target_ref)
        except ValidationError:
            self.reasons.add("UNSAFE_LINK")
            return None

    def paragraph(self, node: Any) -> list[Block]:
        self.paragraph_count += 1
        if self.paragraph_count > self.limits.max_lines:
            raise ResourceLimit
        blocks: list[Block] = []
        runs: list[TextRun] = []
        pstyle = self.style_ref(node)

        def flush() -> None:
            if runs:
                blocks.append(
                    Paragraph(
                        block_id=self.identifier("paragraph", node),
                        type="paragraph",
                        runs=tuple(runs),
                        style_ref=pstyle,
                        **self.provenance(node),
                    )
                )
                runs.clear()

        def walk(parent: Any, destination: Link | None = None) -> None:
            for child in children(parent):
                tag = child.tag.rsplit("}", 1)[-1]
                if tag in {"del", "moveFrom"}:
                    self.reasons.add("REVISION_TEXT_EXCLUDED")
                elif tag == "hyperlink":
                    walk(child, self.link(child))
                elif tag == "r":
                    rp = self.styles.run_properties(node, child)
                    if any(
                        enabled(rp.get(qn("w:" + name)))
                        for name in ("vanish", "webHidden", "specVanish")
                    ):
                        self.reasons.add("HIDDEN_TEXT_EXCLUDED")
                        continue
                    style = self.style_ref(node, child)
                    text = ""

                    def add_run(source: Any = child, style_ref: str = style) -> None:
                        nonlocal text
                        if text:
                            self.characters += len(text)
                            if self.characters > self.limits.max_characters:
                                raise ResourceLimit
                            runs.append(
                                TextRun(
                                    run_id=self.identifier("run", source),
                                    text=text,
                                    link=destination,
                                    style_ref=style_ref,
                                    **self.provenance(source),
                                )
                            )
                            text = ""

                    for item in children(child):
                        kind = item.tag.rsplit("}", 1)[-1]
                        if kind == "t":
                            text += item.text or ""
                        elif kind in {"tab", "cr", "noBreakHyphen", "softHyphen"}:
                            text += {
                                "tab": "\t",
                                "cr": "\n",
                                "noBreakHyphen": "\u2011",
                                "softHyphen": "\u00ad",
                            }[kind]
                        elif kind == "br":
                            if item.get(qn("w:type")) == "page":
                                add_run()
                                flush()
                                blocks.append(
                                    PageBreak(
                                        block_id=self.identifier("break", item),
                                        type="page_break",
                                        **self.provenance(item),
                                    )
                                )
                            else:
                                text += "\n"
                        elif kind in {"drawing", "pict", "object"}:
                            self.reasons.add("UNSUPPORTED_DRAWING")
                            # Preserve textbox text despite unsupported shape reconstruction.
                            for textbox in item.iter(qn("w:txbxContent")):
                                add_run()
                                flush()
                                blocks.extend(self.blocks(textbox))
                        elif kind == "sym":
                            self.reasons.add("UNSUPPORTED_STRUCTURE")
                            text += "\ufffd"
                        elif kind not in {
                            "rPr",
                            "instrText",
                            "fldChar",
                            "lastRenderedPageBreak",
                            "delText",
                        }:
                            self.reasons.add("UNSUPPORTED_STRUCTURE")
                    add_run()
                elif tag in {
                    "ins",
                    "moveTo",
                    "sdt",
                    "sdtContent",
                    "smartTag",
                    "customXml",
                    "fldSimple",
                }:
                    walk(child, destination)
                elif tag not in {
                    "pPr",
                    "bookmarkStart",
                    "bookmarkEnd",
                    "proofErr",
                    "commentRangeStart",
                    "commentRangeEnd",
                }:
                    self.reasons.add("UNSUPPORTED_STRUCTURE")

        if enabled(self.styles.paragraph_properties(node).get(qn("w:pageBreakBefore"))):
            blocks.append(
                PageBreak(
                    block_id=self.identifier("break", node),
                    type="page_break",
                    **self.provenance(node),
                )
            )
        walk(node)
        flush()
        if not blocks:
            blocks.append(
                Paragraph(
                    block_id=self.identifier("paragraph", node),
                    type="paragraph",
                    text="",
                    style_ref=pstyle,
                    **self.provenance(node),
                )
            )
        return blocks

    def list_info(self, paragraph: Any) -> dict[str, Any] | None:
        props = self.styles.paragraph_properties(paragraph).get(qn("w:numPr"))
        numid = value(props, qn("w:numId"))
        if numid is None or numid == "0":
            return None
        level = int(value(props, qn("w:ilvl"), "0"))
        root = self.number_root
        num = (
            next((n for n in root.findall(qn("w:num")) if n.get(qn("w:numId")) == numid), None)
            if root is not None
            else None
        )
        abstractid = value(num, qn("w:abstractNumId"))
        abstract = (
            next(
                (
                    n
                    for n in root.findall(qn("w:abstractNum"))
                    if n.get(qn("w:abstractNumId")) == abstractid
                ),
                None,
            )
            if root is not None
            else None
        )
        definition = (
            next(
                (n for n in abstract.findall(qn("w:lvl")) if n.get(qn("w:ilvl")) == str(level)),
                None,
            )
            if abstract is not None
            else None
        )
        override = (
            next(
                (n for n in num.findall(qn("w:lvlOverride")) if n.get(qn("w:ilvl")) == str(level)),
                None,
            )
            if num is not None
            else None
        )
        if override is not None and override.find(qn("w:lvl")) is not None:
            definition = override.find(qn("w:lvl"))
        if definition is None or not 0 <= level <= 8:
            self.reasons.add("UNSUPPORTED_NUMBERING")
            return None
        start = int(value(override, qn("w:startOverride"), value(definition, qn("w:start"), "1")))
        number_format = value(definition, qn("w:numFmt"), "decimal")
        if start < 1 or number_format == "none":
            self.reasons.add("UNSUPPORTED_NUMBERING")
            return None
        if definition.find(qn("w:lvlRestart")) is not None:
            self.reasons.add("UNSUPPORTED_NUMBERING")
        return {
            "num_id": numid,
            "level": level,
            "format": number_format,
            "marker": value(definition, qn("w:lvlText"), ""),
            "start": start,
        }

    def group_lists(self, entries: list[Any]) -> list[Block]:
        output: list[Block] = []
        index = 0
        while index < len(entries):
            content, info, node = entries[index]
            if info is None:
                output.extend(content)
                index += 1
                continue
            base, numid = info["level"], info["num_id"]
            first_node = node
            items: list[ListItem] = []
            start = self.counters.get((numid, base), info["start"])
            reference = self.paths[node]
            while index < len(entries):
                content, current, node = entries[index]
                if current is None or current["num_id"] != numid or current["level"] < base:
                    break
                if current["level"] > base:
                    end = index
                    while (
                        end < len(entries)
                        and entries[end][1] is not None
                        and entries[end][1]["num_id"] == numid
                        and entries[end][1]["level"] > base
                    ):
                        end += 1
                    nested = self.group_lists(entries[index:end])
                    items[-1] = items[-1].model_copy(
                        update={"blocks": (*items[-1].blocks, *nested)}
                    )
                    index = end
                    continue
                self.counters[(numid, base)] = (
                    self.counters.get((numid, base), current["start"]) + 1
                )
                for key in list(self.counters):
                    if key[0] == numid and key[1] > base:
                        del self.counters[key]
                items.append(ListItem(item_id=self.identifier("item", node), blocks=tuple(content)))
                index += 1
            identity = self.identifier("list", first_node)
            output.append(
                ListBlock(
                    block_id=identity,
                    type="list",
                    ordered=info["format"] != "bullet",
                    start=start,
                    items=tuple(items),
                    source_reference=reference,
                )
            )
            self.numbering.append(
                Numbering(
                    block_id=identity,
                    num_id=numid,
                    level=base,
                    format=info["format"],
                    marker=info["marker"],
                )
            )
        return output

    def blocks(self, container: Any) -> list[Block]:
        entries = []
        for node in children(container):
            tag = node.tag.rsplit("}", 1)[-1]
            if tag == "p":
                entries.append((self.paragraph(node), self.list_info(node), node))
            elif tag == "tbl":
                entries.append((self.table(node), None, node))
            elif tag in {"del", "moveFrom"}:
                self.reasons.add("REVISION_TEXT_EXCLUDED")
            elif tag in {"sdt", "sdtContent", "ins", "moveTo", "customXml"}:
                entries.append((self.blocks(node), None, node))
            elif tag not in {"sectPr", "tcPr", "sdtPr"}:
                self.reasons.add("UNSUPPORTED_STRUCTURE")
        return self.group_lists(entries)

    def table(self, node: Any) -> list[Block]:
        props = node.find(qn("w:tblPr"))
        if props is not None and any(
            props.find(qn("w:" + tag)) is not None for tag in ("tblStyle", "tblBorders", "shd")
        ):
            self.reasons.add("UNSUPPORTED_STYLE")
        grid = node.find(qn("w:tblGrid"))
        widths = tuple(float(c.get(qn("w:w"))) / 20 for c in grid) if grid is not None else ()
        rows = node.findall(qn("w:tr"))
        if not 1 <= len(widths) <= 30 or not 1 <= len(rows) <= 200:
            raise ResourceLimit
        builders: list[list[dict[str, Any]]] = []
        active: dict[int, dict[str, Any]] = {}
        try:
            for row in rows:
                cells, col, next_active = [], 0, {}
                if row.find("./" + qn("w:trPr") + "/" + qn("w:gridBefore")) is not None:
                    raise ValueError
                for cell in row.findall(qn("w:tc")):
                    props = cell.find(qn("w:tcPr"))
                    span = int(value(props, qn("w:gridSpan"), "1"))
                    merge = props.find(qn("w:vMerge")) if props is not None else None
                    content = self.blocks(cell)
                    if merge is not None and merge.get(qn("w:val")) != "restart":
                        origin = active.get(col)
                        if origin is None or origin["column_span"] != span:
                            raise ValueError
                        origin["row_span"] += 1
                        extra = [b for b in content if not isinstance(b, Paragraph) or b.text]
                        if extra:
                            self.reasons.add("UNSUPPORTED_TABLE")
                            origin["blocks"] += tuple(extra)
                        next_active[col] = origin
                    else:
                        data = dict(
                            cell_id=self.identifier("cell", cell),
                            column=col,
                            column_span=span,
                            row_span=1,
                            blocks=tuple(content),
                            **self.provenance(cell),
                        )
                        cells.append(data)
                        if merge is not None:
                            next_active[col] = data
                    col += span
                if col != len(widths):
                    raise ValueError
                builders.append(cells)
                active = next_active
            result = Table(
                block_id=self.identifier("table", node),
                type="table",
                column_widths_pt=widths,
                rows=tuple(
                    TableRow(
                        row_id=self.identifier("row", row),
                        cells=tuple(TableCell(**cell) for cell in cells),
                    )
                    for row, cells in zip(rows, builders, strict=True)
                ),
                **self.provenance(node),
            )
            return [result]
        except (ValueError, ValidationError):
            self.reasons.add("UNSUPPORTED_TABLE")
            return [
                b for row in rows for cell in row.findall(qn("w:tc")) for b in self.blocks(cell)
            ]

    def page(self, section: Any, index: int) -> Page:
        width, height = section.page_width.pt, section.page_height.pt
        margins = Margins(
            **{
                name: getattr(section, name + "_margin").pt
                for name in ("top", "bottom", "left", "right")
            }
        )
        cols = section._sectPr.find(qn("w:cols"))
        explicit = cols.findall(qn("w:col")) if cols is not None else []
        count = int(cols.get(qn("w:num"), str(len(explicit) or 1))) if cols is not None else 1
        if not 1 <= count <= 8:
            raise ResourceLimit
        gap = float(cols.get(qn("w:space"), "720")) / 20 if cols is not None else 36.0
        if explicit and len(explicit) != count:
            raise ValueError
        available = width - margins.left - margins.right
        x, columns = margins.left, []
        for col in range(count):
            size = (
                float(explicit[col].get(qn("w:w"))) / 20
                if explicit
                else (available - gap * (count - 1)) / count
            )
            columns.append(
                Column(
                    column_id=f"column_{index}_{col}",
                    bbox=BoundingBox(x0=x, y0=margins.top, x1=x + size, y1=height - margins.bottom),
                )
            )
            x += size + (float(explicit[col].get(qn("w:space"), "0")) / 20 if explicit else gap)
        return Page(
            page_number=index + 1,
            width_pt=width,
            height_pt=height,
            orientation="portrait" if width <= height else "landscape",
            margins_pt=margins,
            columns=tuple(columns),
        )

    def build(self, content: bytes) -> DOCXParseResult:
        body = self.document.element.body
        native = list(self.document.sections)
        if not 1 <= len(native) <= 100:
            raise ResourceLimit
        pages = tuple(self.page(s, i) for i, s in enumerate(native))
        settings, sections = [], []
        boundary_nodes = {s._sectPr: i for i, s in enumerate(native)}
        groups: list[list[Any]] = [[] for _ in native]
        group = 0
        for node in children(body):
            if node.tag == qn("w:sectPr"):
                continue
            groups[group].append(node)
            boundary = node.find("./" + qn("w:pPr") + "/" + qn("w:sectPr"))
            if boundary in boundary_nodes:
                group += 1
        inherited: dict[tuple[str, str], str] = {}
        section_ids = [f"native_section_{i}" for i in range(len(native))]
        for index, section in enumerate(native):
            node = section._sectPr
            kind = value(node, qn("w:type"), "nextPage")
            break_kind = {
                "continuous": "continuous",
                "nextPage": "next_page",
                "oddPage": "odd_page",
                "evenPage": "even_page",
            }.get(kind)
            if break_kind is None:
                self.reasons.add("UNSUPPORTED_STRUCTURE")
                break_kind = "next_page"
            # Group without moving source nodes or mutating the native package.
            entries = []
            for child in groups[index]:
                if child.tag == qn("w:p"):
                    entries.append((self.paragraph(child), self.list_info(child), child))
                elif child.tag == qn("w:tbl"):
                    entries.append((self.table(child), None, child))
                else:
                    entries.append((self.blocks_proxy(child), None, child))
            content_blocks = self.group_lists(entries)
            if index + 1 < len(native):
                target = native[index + 1]._sectPr
                next_kind = value(target, qn("w:type"), "nextPage")
                mode = {
                    "continuous": "continuous",
                    "oddPage": "odd_page",
                    "evenPage": "even_page",
                }.get(next_kind, "next_page")
                content_blocks.append(
                    SectionBreak(
                        block_id=self.identifier("section_break", node),
                        type="section_break",
                        break_kind=mode,
                        target_section_id=section_ids[index + 1],
                        **self.provenance(node),
                    )
                )
            sections.append(
                Section(
                    section_id=section_ids[index],
                    section_type="unknown",
                    original_heading="",
                    blocks=tuple(content_blocks),
                    **self.provenance(node),
                )
            )
            bindings = []
            for story_kind in ("header", "footer"):
                explicit = {
                    n.get(qn("w:type"), "default"): n.get(qn("r:id"))
                    for n in node.findall(qn("w:" + story_kind + "Reference"))
                }
                for variant in ("default", "first", "even"):
                    key = (story_kind, variant)
                    if variant in explicit:
                        rid = explicit[variant]
                        rel = self.document.part.rels[rid]
                        if rel.is_external or not rel.reltype.endswith("/" + story_kind):
                            raise ValueError
                        inherited[key] = str(rel.target_part.partname).lstrip("/")
                    partname = inherited.get(key)
                    if not partname:
                        continue
                    if partname not in self.stories:
                        story_root = self.part_objects[partname].element
                        self.stories[partname] = Section(
                            section_id=self.identifier("story", story_root),
                            section_type="header" if story_kind == "header" else "unknown",
                            original_heading="",
                            blocks=tuple(self.blocks(story_root)),
                            **self.provenance(story_root),
                        )
                    active = (
                        variant == "default"
                        or variant == "first"
                        and section.different_first_page_header_footer
                        or variant == "even"
                        and self.document.settings.odd_and_even_pages_header_footer
                    )
                    bindings.append(
                        StoryBinding(
                            kind=story_kind,
                            variant=variant,
                            section_id=self.stories[partname].section_id,
                            inherited=variant not in explicit,
                            enabled=bool(active),
                        )
                    )
            settings.append(
                NativeSection(
                    section_id=section_ids[index],
                    layout_index=index,
                    source_reference=self.paths[node],
                    break_kind=break_kind,
                    header_distance_pt=section.header_distance.pt
                    if section.header_distance is not None
                    else None,
                    footer_distance_pt=section.footer_distance.pt
                    if section.footer_distance is not None
                    else None,
                    gutter_pt=section.gutter.pt if section.gutter is not None else 0.0,
                    different_first_page=section.different_first_page_header_footer,
                    stories=tuple(bindings),
                )
            )
        sections.extend(self.stories.values())
        if not self.registry:
            self.style_ref(body)
        warnings = [
            DocumentWarning(code="DOCX_PAGE_COUNT_UNVERIFIED"),
            DocumentWarning(code="LAYOUT_REVIEW_REQUIRED"),
        ]
        if any(s.font_family is None or s.font_size_pt is None for s in self.registry.values()):
            warnings.append(DocumentWarning(code="FONT_UNAVAILABLE"))
            self.reasons.add("UNSUPPORTED_STYLE")
        unsupported = bool(
            self.reasons
            & {
                "UNSUPPORTED_DRAWING",
                "UNSUPPORTED_STRUCTURE",
                "UNSUPPORTED_TABLE",
                "UNSUPPORTED_STYLE",
                "UNSUPPORTED_NUMBERING",
            }
        )
        if unsupported:
            warnings.append(DocumentWarning(code="UNSUPPORTED_LAYOUT"))
        result = Document(
            schema_version="1.0",
            document_id=self.identity,
            source_format="docx",
            source_sha256=sha256(content).hexdigest(),
            revision=1,
            layout=Layout(pages=pages, page_count_verified=False),
            styles=self.registry,
            sections=tuple(sections),
            evidence=tuple(self.evidence),
            warnings=tuple(warnings),
            layout_status="unsupported" if unsupported else "unassessed",
        )
        return DOCXParseResult(
            status="needs_review" if self.reasons else "parsed",
            document=result,
            reasons=tuple(sorted(self.reasons)),
            native_sections=tuple(settings),
            numbering=tuple(self.numbering),
        )

    def blocks_proxy(self, child: Any) -> list[Block]:
        if child.tag in {qn("w:del"), qn("w:moveFrom")}:
            self.reasons.add("REVISION_TEXT_EXCLUDED")
            return []
        self.reasons.add("UNSUPPORTED_STRUCTURE")
        return self.blocks(child)


def extract_docx(
    content: bytes, document_id: UUID, limits: DOCXLimits = DEFAULT_LIMITS
) -> DOCXParseResult:
    if len(content) > limits.max_bytes:
        return DOCXParseResult(status="rejected", reasons=("FILE_LIMIT",))
    try:
        inspection = inspect_docx_bytes(
            content,
            {
                "pages": limits.max_pages,
                "expanded": limits.max_expanded_bytes,
                "entries": limits.max_entries,
                "ratio": limits.max_compression_ratio,
            },
        )
        error = inspection.get("error")
        if error:
            reason: DocxReason = (
                "ARCHIVE_LIMIT"
                if error == "ARCHIVE_LIMIT"
                else "PAGE_LIMIT"
                if error == "INVALID_PAGES_OR_STRUCTURE"
                else "UNSAFE_DOCUMENT"
            )
            return DOCXParseResult(status="rejected", reasons=(reason,))
        return Producer(content, document_id, limits).build(content)
    except ResourceLimit:
        return DOCXParseResult(status="rejected", reasons=("RESOURCE_LIMIT",))
    except (DefusedXmlException, UnsafeDocument):
        return DOCXParseResult(status="rejected", reasons=("UNSAFE_DOCUMENT",))
    except ValidationError as error:
        if any(
            item["type"] == "document_limit"
            for item in error.errors(include_input=False, include_context=False)
        ):
            return DOCXParseResult(status="rejected", reasons=("RESOURCE_LIMIT",))
        return DOCXParseResult(status="invalid", reasons=("INVALID_DOCX",))
    except Exception:
        return DOCXParseResult(status="invalid", reasons=("INVALID_DOCX",))
