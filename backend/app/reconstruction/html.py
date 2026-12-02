"""Escaped inert HTML; generated CSS values come only from validated numeric/enumerated fields."""

from html import escape

from app.cdm.models import Block, Document, ListBlock, Paragraph, Table
from app.reconstruction.contracts import MappedStyle, Reconstruction
from app.reconstruction.service import ReconstructionError, validate_layout


def style_css(style: MappedStyle, *, paragraph: bool = False) -> str:
    source = style.source
    css = (
        f"font-family:'{style.family}';font-size:{style.size_pt}pt;"
        f"font-weight:{source.font_weight or 400};color:{source.color};"
        f"font-style:{'italic' if source.italic else 'normal'};"
        f"text-decoration:{'underline' if source.underline else 'none'};"
    )
    if paragraph:
        css += (
            f"text-align:{source.alignment};margin:{source.space_before_pt}pt 0 "
            f"{source.space_after_pt}pt {source.indent_left_pt}pt;"
            f"text-indent:{source.first_line_indent_pt}pt;"
            f"line-height:{str(source.line_height_pt) + 'pt' if source.line_height_pt else '1.0'};"
        )
    return css


def logical_text(blocks: tuple[Block, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for block in blocks:
        if isinstance(block, Paragraph):
            result.append(block.text or "")
        elif isinstance(block, Table):
            for row in block.rows:
                for cell in row.cells:
                    result.extend(logical_text(cell.blocks))
        elif isinstance(block, ListBlock):
            for item in block.items:
                result.extend(logical_text(item.blocks))
    return tuple(result)


def to_html(document: Document, layout: Reconstruction) -> str:
    validate_layout(document, layout)
    if layout.status == "blocked":
        raise ReconstructionError("RECONSTRUCTION_BLOCKED")
    styles = {s.style_id: s for s in layout.styles}

    def mapped(ref: str | None, inherited: str | None = None) -> MappedStyle:
        return styles[ref or inherited or document.default_style_ref]

    def block_html(block: Block, inherited: str | None = None) -> str:
        identifier = escape(block.block_id, quote=True)
        selected = block.style_ref or inherited
        if isinstance(block, Paragraph):
            content = (
                "".join(
                    f'<span data-run-id="{escape(r.run_id, quote=True)}" '
                    f'style="{style_css(mapped(r.style_ref, selected))}">{escape(r.text)}</span>'
                    for r in block.runs
                )
                if block.runs
                else escape(block.text or "")
            )
            return (
                f'<div class="paragraph" data-id="{identifier}" '
                f'style="{style_css(mapped(selected), paragraph=True)}">{content}</div>'
            )
        if isinstance(block, Table):
            columns = "".join(f'<col style="width:{w}pt">' for w in block.column_widths_pt)
            rows = "".join(
                f'<tr data-row-id="{escape(row.row_id, quote=True)}">'
                + "".join(
                    f'<td data-cell-id="{escape(cell.cell_id, quote=True)}">'
                    + "".join(block_html(b, cell.style_ref or selected) for b in cell.blocks)
                    + "</td>"
                    for cell in row.cells
                )
                + "</tr>"
                for row in block.rows
            )
            return (
                f'<table data-id="{identifier}" style="width:{sum(block.column_widths_pt)}pt">'
                f"<colgroup>{columns}</colgroup><tbody>{rows}</tbody></table>"
            )
        if isinstance(block, ListBlock):
            tag = "ol" if block.ordered else "ul"
            start = f' start="{block.start}"' if block.ordered else ""
            entries = "".join(
                f'<li data-item-id="{escape(item.item_id, quote=True)}">'
                + "".join(block_html(b, selected) for b in item.blocks)
                + "</li>"
                for item in block.items
            )
            return f'<{tag} data-id="{identifier}"{start}>{entries}</{tag}>'
        raise ReconstructionError("RECONSTRUCTION_BLOCKED")

    pages = []
    for page in layout.pages:
        meta = page.metadata
        margins = meta.margins_pt
        content = []
        if page.mode == "positioned":
            for block, placement in zip(page.blocks, page.placements, strict=True):
                css = (
                    f"left:{placement.bounds.x0}pt;top:{placement.bounds.y0}pt;"
                    f"width:{placement.width_pt}pt;"
                )
                content.append(f'<div class="frame" style="{css}">{block_html(block)}</div>')
        else:
            gap = max(0.0, meta.columns[-1].bbox.x0 - meta.columns[0].bbox.x1)
            css = (
                f"padding:{margins.top}pt {margins.right}pt {margins.bottom}pt "
                f"{margins.left}pt;column-count:{len(meta.columns)};column-gap:{gap}pt;"
            )
            content.append(
                f'<div class="flow" style="{css}">'
                + "".join(block_html(b) for b in page.blocks)
                + "</div>"
            )
        pages.append(
            f'<section class="page" data-page="{meta.page_number}" '
            f'style="width:{meta.width_pt}pt;height:{meta.height_pt}pt">'
            + "".join(content)
            + "</section>"
        )
    return (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">"
        "<style>@page{margin:0}*{box-sizing:border-box}html,body{margin:0;padding:0}"
        ".page{position:relative;break-after:page}.page:last-child{break-after:auto}"
        ".frame{position:absolute}.paragraph{white-space:pre-wrap;overflow-wrap:normal;min-height:1em}"
        ".frame>.paragraph{margin:0!important;text-indent:0!important}"
        ".flow{width:100%;height:100%;column-fill:auto}"
        "table{border-collapse:collapse;table-layout:fixed;break-inside:avoid}"
        "td{padding:0;vertical-align:top}ul,ol{padding-left:0;list-style-position:inside;margin:0}"
        "li>.paragraph:first-child{display:inline}li{break-inside:avoid}"
        '</style></head><body contenteditable="false">' + "".join(pages) + "</body></html>"
    )
