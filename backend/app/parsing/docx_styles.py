"""Effective Word properties; values without a known font remain explicitly unknown."""

from typing import Any, overload

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from app.cdm.models import Style
from app.parsing.docx_contracts import DocxReason


@overload
def value(node: Any, path: str, default: str) -> str: ...


@overload
def value(node: Any, path: str, default: None = None) -> str | None: ...


def value(node: Any, path: str, default: str | None = None) -> str | None:
    child = node.find(path) if node is not None else None
    return child.get(qn("w:val"), default) if child is not None else default


def enabled(node: Any) -> bool:
    return node is not None and node.get(qn("w:val"), "true").lower() not in {"0", "false", "off"}


def properties(*nodes: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for node in nodes:
        if node is not None:
            for child in node:
                if isinstance(child.tag, str):
                    # Partial attribute overrides inherit unspecified attributes (e.g. rFonts).
                    prior = result.get(child.tag)
                    if prior is not None:
                        from copy import deepcopy

                        merged = deepcopy(prior)
                        merged.attrib.update(child.attrib)
                        for grandchild in child:
                            prior_child = merged.find(grandchild.tag)
                            if prior_child is not None:
                                merged.remove(prior_child)
                            merged.append(deepcopy(grandchild))
                        result[child.tag] = merged
                    else:
                        result[child.tag] = child
    return result


class Styles:
    def __init__(self, root: Any, theme: Any, reasons: set[DocxReason]) -> None:
        self.root, self.theme, self.reasons = root, theme, reasons
        self.definitions = {s.get(qn("w:styleId")): s for s in root.findall(qn("w:style"))}
        self.default = next(
            (
                k
                for k, s in self.definitions.items()
                if s.get(qn("w:type")) == "paragraph" and s.get(qn("w:default")) == "1"
            ),
            "Normal",
        )

    def chain(self, identity: str | None) -> list[Any]:
        nodes: list[Any] = []
        seen = set()
        while identity:
            if identity in seen or identity not in self.definitions:
                self.reasons.add("UNSUPPORTED_STYLE")
                break
            seen.add(identity)
            node = self.definitions[identity]
            nodes.insert(0, node)
            identity = value(node, qn("w:basedOn"))
        return nodes

    def paragraph_properties(self, paragraph: Any) -> dict[str, Any]:
        own = paragraph.find(qn("w:pPr"))
        identity = value(own, qn("w:pStyle"), self.default)
        return properties(
            self.root.find(
                "./" + qn("w:docDefaults") + "/" + qn("w:pPrDefault") + "/" + qn("w:pPr")
            ),
            *(s.find(qn("w:pPr")) for s in self.chain(identity)),
            own,
        )

    def run_properties(self, paragraph: Any, run: Any) -> dict[str, Any]:
        ppr = paragraph.find(qn("w:pPr"))
        own = run.find(qn("w:rPr")) if run is not None else None
        defaults = self.root.find(
            "./" + qn("w:docDefaults") + "/" + qn("w:rPrDefault") + "/" + qn("w:rPr")
        )
        inherited = [
            s.find(qn("w:rPr"))
            for s in self.chain(value(ppr, qn("w:pStyle"), self.default))
            + self.chain(value(own, qn("w:rStyle")))
        ]
        result = properties(defaults, *inherited, own)
        # Word style-level toggles differ from direct run on/off formatting.
        for name in ("b", "i", "vanish"):
            tag = qn("w:" + name)
            state = enabled(defaults.find(tag)) if defaults is not None else False
            for level in inherited:
                if level is not None and enabled(level.find(tag)):
                    state = not state
            if own is not None and own.find(tag) is not None:
                state = enabled(own.find(tag))
            flag = OxmlElement("w:" + name)
            flag.set(qn("w:val"), "1" if state else "0")
            result[tag] = flag
        return result

    def style(self, paragraph: Any, run: Any = None) -> Style:
        rp, pp = self.run_properties(paragraph, run), self.paragraph_properties(paragraph)

        def attr(
            props: dict[str, Any], key: str, name: str, default: str | None = None
        ) -> str | None:
            node = props.get(qn("w:" + key))
            return node.get(qn("w:" + name), default) if node is not None else default

        font = attr(rp, "rFonts", "ascii") or attr(rp, "rFonts", "hAnsi")
        theme_font = attr(rp, "rFonts", "asciiTheme") or attr(rp, "rFonts", "hAnsiTheme")
        if font is None and theme_font and self.theme is not None:
            ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
            branch = "majorFont" if theme_font.startswith("major") else "minorFont"
            latin = self.theme.find(f".//{ns}{branch}/{ns}latin")
            font = latin.get("typeface") if latin is not None else None
        size_value = attr(rp, "sz", "val")
        size = float(size_value) / 2 if size_value else None
        color = attr(rp, "color", "val", "000000")
        color = "000000" if color == "auto" else color
        alignment = attr(pp, "jc", "val", "left") or "left"
        alignment = {"both": "justify", "start": "left", "end": "right"}.get(alignment, alignment)
        if alignment not in {"left", "center", "right", "justify"}:
            self.reasons.add("UNSUPPORTED_STYLE")
            alignment = "left"
        if any(qn("w:" + k) in pp for k in ("framePr", "tabs", "pBdr")) or any(
            qn("w:" + k) in rp for k in ("strike", "dstrike", "vertAlign", "position", "shd")
        ):
            self.reasons.add("UNSUPPORTED_STYLE")
        line = attr(pp, "spacing", "line")
        line_height = (
            float(line or "0") / 20
            if attr(pp, "spacing", "lineRule") in {"exact", "atLeast"}
            else size * float(line) / 240
            if size and line
            else None
        )
        return Style(
            font_family=font,
            font_size_pt=size,
            color="#" + str(color),
            font_weight=700 if enabled(rp.get(qn("w:b"))) else 400,
            italic=enabled(rp.get(qn("w:i"))),
            underline=qn("w:u") in rp and attr(rp, "u", "val", "single") not in {"none", "0"},
            alignment=alignment,
            space_before_pt=float(attr(pp, "spacing", "before", "0") or "0") / 20,
            space_after_pt=float(attr(pp, "spacing", "after", "0") or "0") / 20,
            indent_left_pt=float(attr(pp, "ind", "left", "0") or "0") / 20,
            first_line_indent_pt=(
                float(attr(pp, "ind", "firstLine", "0") or "0")
                - float(attr(pp, "ind", "hanging", "0") or "0")
            )
            / 20,
            line_height_pt=line_height,
        )
