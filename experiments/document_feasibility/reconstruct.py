"""Positioned HTML reconstruction with escaped text and fixed page geometry."""

import re
from html import escape
from math import isfinite

from .models import CDM, DocumentError


def to_html(document: CDM) -> str:
    if not document.pages or not document.blocks:
        raise DocumentError("EMPTY_DOCUMENT")
    content = []
    for index, page in enumerate(document.pages):
        if any(not isfinite(v) or v <= 0 for v in (page.width, page.height)):
            raise DocumentError("INVALID_LAYOUT_METADATA")
        blocks = []
        for block in document.blocks:
            if block.page != index:
                continue
            if (
                not re.fullmatch(r"[0-9a-fA-F]{6}", block.color)
                or any(
                    not isfinite(v)
                    for v in (block.x, block.y, block.width, block.height, block.size)
                )
                or block.size <= 0
            ):
                raise DocumentError("INVALID_STYLE_METADATA")
            # Preserve position, allow expansion into measured whitespace; never shrink type.
            right = page.width - page.margins[1]
            if page.columns == 2 and block.x < page.width / 2:
                right = page.width / 2 - 12
            width = max(block.width, right - block.x)
            style = (
                f"left:{block.x:.4f}pt;top:{block.y:.4f}pt;width:{width:.4f}pt;"
                f"font-size:{block.size:.4f}pt;line-height:1.0;"
                f"font-weight:{700 if block.bold else 400};color:#{block.color};"
            )
            blocks.append(
                f'<div class="block" data-id="{escape(block.id, quote=True)}" '
                f'style="{style}">{escape(block.text)}</div>'
            )
        content.append(
            f'<section class="page" style="width:{page.width}pt;'
            f'height:{page.height}pt">{"".join(blocks)}</section>'
        )
    return (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">"
        "<style>@page{margin:0}*{box-sizing:border-box}html,body{margin:0;padding:0}"
        ".page{position:relative;break-after:page}.page:last-child{break-after:auto}"
        ".block{position:absolute;font-family:Arial,sans-serif;white-space:pre-wrap;"
        "overflow-wrap:normal;margin:0;padding:0}</style></head><body>"
        + "".join(content)
        + "</body></html>"
    )
