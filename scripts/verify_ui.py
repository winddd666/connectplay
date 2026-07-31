"""Browser smoke test for a running ConnectPlay server."""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright


def assert_canvas_is_drawn(page: Page) -> None:
    colors = page.locator(".board-canvas").evaluate(
        """(canvas) => {
          const context = canvas.getContext('2d');
          const width = canvas.width;
          const height = canvas.height;
          const pixels = context.getImageData(0, 0, width, height).data;
          const colors = new Set();
          const stride = Math.max(4, Math.floor((width * height) / 4000) * 4);
          for (let index = 0; index < pixels.length; index += stride) {
            colors.add(`${pixels[index]}:${pixels[index + 1]}:${pixels[index + 2]}`);
            if (colors.size > 8) break;
          }
          return colors.size;
        }"""
    )
    if colors < 3:
        raise AssertionError(f"canvas appears blank: only {colors} sampled colors")


def verify_desktop(page: Page, url: str, output: Path) -> None:
    errors: list[str] = []
    page.on(
        "console",
        lambda message: errors.append(message.text) if message.type == "error" else None,
    )
    page.goto(url, wait_until="networkidle")
    page.locator(".board-canvas").wait_for(state="visible")
    page.wait_for_function(
        "document.querySelector('.position-summary strong')?.textContent === '0'"
    )
    assert_canvas_is_drawn(page)

    canvas = page.locator(".board-canvas")
    bounds = canvas.bounding_box()
    if bounds is None:
        raise AssertionError("board canvas has no bounds")
    canvas.click(position={"x": bounds["width"] / 2, "y": bounds["height"] / 2})
    page.wait_for_function(
        "document.querySelector('.position-summary strong')?.textContent === '1'"
    )
    page.get_by_role("button", name="分析", exact=True).click()
    page.wait_for_function("document.querySelectorAll('.candidate-list button').length > 0")
    assert_canvas_is_drawn(page)

    overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if overflow:
        raise AssertionError("desktop layout overflows horizontally")
    if errors:
        raise AssertionError(f"browser console errors: {errors}")
    page.screenshot(path=str(output), full_page=True)


def verify_mobile(page: Page, url: str, output: Path) -> None:
    page.goto(url, wait_until="networkidle")
    page.locator(".board-canvas").wait_for(state="visible")
    page.wait_for_function(
        "document.querySelector('.position-summary strong')?.textContent === '0'"
    )
    assert_canvas_is_drawn(page)
    overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if overflow:
        raise AssertionError("mobile layout overflows horizontally")
    page.screenshot(path=str(output), full_page=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--desktop", type=Path, default=Path("/tmp/connectplay-desktop.png"))
    parser.add_argument("--mobile", type=Path, default=Path("/tmp/connectplay-mobile.png"))
    args = parser.parse_args()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        desktop = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        verify_desktop(desktop, args.url, args.desktop)
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        verify_mobile(mobile, args.url, args.mobile)
        browser.close()

    print(f"desktop screenshot: {args.desktop}")
    print(f"mobile screenshot: {args.mobile}")


if __name__ == "__main__":
    main()
