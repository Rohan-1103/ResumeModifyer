"""Offline bounded Chromium measurement, with no public export/storage endpoint."""

import asyncio

from playwright.async_api import async_playwright

from app.cdm.models import Document
from app.reconstruction.contracts import Reconstruction, RenderedDocument, RenderLimits
from app.reconstruction.html import to_html
from app.reconstruction.service import ReconstructionError

# Only this fixed trusted program is evaluated; resume text never becomes executable code.
MEASURE = """() => {
  const issues=[];
  for(const page of document.querySelectorAll('.page')) {
    const box=page.getBoundingClientRect();
    const rects=[];
    for(const node of page.querySelectorAll('.paragraph')) {
      if(!node.textContent) continue;
      const range=document.createRange(); range.selectNodeContents(node);
      const r=range.getBoundingClientRect();
      if(r.left<box.left-0.5 || r.right>box.right+0.5 ||
         r.top<box.top-0.5 || r.bottom>box.bottom+0.5) issues.push('CLIPPED');
      rects.push(r);
    }
    for(let i=0;i<rects.length;i++) for(let j=i+1;j<rects.length;j++) {
      const a=rects[i],b=rects[j];
      if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 &&
         Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1) issues.push('OVERLAP');
    }
  }
  return issues.length;
}"""

DEFAULT_LIMITS = RenderLimits()


async def render_layout(
    document: Document,
    layout: Reconstruction,
    *,
    executable_path: str | None = None,
    limits: RenderLimits = DEFAULT_LIMITS,
) -> RenderedDocument:
    html = to_html(document, layout)
    if len(html.encode("utf-8")) > limits.max_html_bytes:
        raise ReconstructionError("RECONSTRUCTION_LIMIT")
    first = layout.pages[0].metadata
    if any(
        (p.metadata.width_pt, p.metadata.height_pt) != (first.width_pt, first.height_pt)
        for p in layout.pages
    ):
        raise ReconstructionError("MIXED_PAGE_SIZES_UNSUPPORTED")

    async def run() -> RenderedDocument:
        async with async_playwright() as driver:
            browser = await driver.chromium.launch(
                executable_path=executable_path,
                headless=True,
                chromium_sandbox=True,
                timeout=limits.timeout_seconds * 1000,
            )
            try:
                context = await browser.new_context(
                    java_script_enabled=False,
                    service_workers="block",
                    accept_downloads=False,
                )
                await context.route("**/*", lambda route: route.abort())
                page = await context.new_page()
                page.set_default_timeout(limits.timeout_seconds * 1000)
                await page.set_content(html, wait_until="load")
                if await page.evaluate(MEASURE):
                    raise ReconstructionError("RECONSTRUCTION_OVERFLOW")
                pdf = await page.pdf(
                    width=f"{first.width_pt / 72}in",
                    height=f"{first.height_pt / 72}in",
                    print_background=True,
                    margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
                )
                if len(pdf) > limits.max_pdf_bytes:
                    raise ReconstructionError("RECONSTRUCTION_LIMIT")
                return RenderedDocument(
                    document_digest=layout.document_digest, pdf=pdf, browser_version=browser.version
                )
            finally:
                await browser.close()

    try:
        return await asyncio.wait_for(run(), timeout=limits.timeout_seconds)
    except ReconstructionError:
        raise
    except TimeoutError:
        raise ReconstructionError("RENDER_TIMEOUT") from None
    except asyncio.CancelledError:
        raise
    except Exception:
        raise ReconstructionError("RENDER_UNAVAILABLE") from None
