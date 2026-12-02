import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.reconstruction.contracts import RenderLimits
from app.reconstruction.renderer import render_layout
from app.reconstruction.service import ReconstructionError, build_layout

pytestmark = [pytest.mark.unit, pytest.mark.asyncio]


@pytest.fixture
def browser_mock(monkeypatch):
    page = MagicMock()
    page.set_content = AsyncMock()
    page.evaluate = AsyncMock(return_value=0)
    page.pdf = AsyncMock(return_value=b"synthetic PDF")
    context = AsyncMock()
    context.new_page.return_value = page
    browser = AsyncMock()
    browser.new_context.return_value = context
    browser.version = "synthetic browser"
    driver = MagicMock()
    driver.chromium.launch = AsyncMock(return_value=browser)
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=driver)
    manager.__aexit__ = AsyncMock(return_value=None)
    monkeypatch.setattr("app.reconstruction.renderer.async_playwright", lambda: manager)
    return driver, browser, context, page


async def test_renderer_network_denial_and_cleanup(layout_document, browser_mock):
    doc = layout_document()
    driver, browser, context, page = browser_mock
    result = await render_layout(doc, build_layout(doc))
    assert result.pdf == b"synthetic PDF" and not result.grants_edit_permission
    assert driver.chromium.launch.call_args.kwargs["chromium_sandbox"]
    assert context.route.call_args.args[0] == "**/*"
    route = AsyncMock()
    await context.route.call_args.args[1](route)
    route.abort.assert_awaited_once()
    assert browser.new_context.call_args.kwargs["java_script_enabled"] is False
    assert "width" in page.pdf.call_args.kwargs
    browser.close.assert_awaited_once()


@pytest.mark.parametrize("failure", ["overflow", "native", "size", "timeout", "cancel"])
async def test_renderer_failure_cleanup(layout_document, browser_mock, failure):
    _, browser, _, page = browser_mock
    doc = layout_document()
    limits = RenderLimits()
    expected = "RENDER_UNAVAILABLE"
    if failure == "overflow":
        page.evaluate.return_value = 1
        expected = "RECONSTRUCTION_OVERFLOW"
    elif failure == "size":
        page.pdf.return_value = b"x" * 1025
        limits = RenderLimits(max_pdf_bytes=1024)
        expected = "RECONSTRUCTION_LIMIT"
    elif failure == "timeout":

        async def slow(*args, **kwargs):
            await asyncio.sleep(0.2)

        page.set_content.side_effect = slow
        limits = RenderLimits(timeout_seconds=0.01)
        expected = "RENDER_TIMEOUT"
    elif failure == "cancel":
        page.set_content.side_effect = asyncio.CancelledError()
    else:
        page.set_content.side_effect = RuntimeError("private document text")
    if failure == "cancel":
        with pytest.raises(asyncio.CancelledError):
            await render_layout(doc, build_layout(doc), limits=limits)
    else:
        with pytest.raises(ReconstructionError, match=expected):
            await render_layout(doc, build_layout(doc), limits=limits)
    browser.close.assert_awaited_once()


async def test_oversize_html_rejected_before_browser(layout_document, browser_mock):
    doc = layout_document(texts=("x" * 2000,))
    with pytest.raises(ReconstructionError, match="LIMIT"):
        await render_layout(doc, build_layout(doc), limits=RenderLimits(max_html_bytes=1024))
    browser_mock[0].chromium.launch.assert_not_called()


async def test_mixed_page_sizes_explicitly_rejected(layout_document, browser_mock):
    doc = layout_document(source_format="docx")
    first = doc.layout.pages[0]
    second = first.model_copy(
        update={
            "page_number": 2,
            "height_pt": 810.0,
            "columns": (first.columns[0].model_copy(update={"column_id": "second_col"}),),
        }
    )
    section = doc.sections[0].model_copy(update={"section_id": "second_section", "blocks": ()})
    doc = doc.model_copy(
        update={
            "layout": doc.layout.model_copy(update={"pages": (first, second)}),
            "sections": (*doc.sections, section),
        }
    )
    with pytest.raises(ReconstructionError, match="MIXED_PAGE_SIZES"):
        await render_layout(doc, build_layout(doc))
