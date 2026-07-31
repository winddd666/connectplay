"""Playwright acceptance checks for a running ConnectPlay server."""

# ruff: noqa: E501 -- embedded browser JavaScript is clearer without Python line wrapping.

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

MOCK_ANALYSIS_AND_SEARCH = r"""
(() => {
  const nativeFetch = window.fetch.bind(window);
  const audit = {
    analyses: [],
    analysisAborted: 0,
    searches: [],
    searchAborted: 0,
    searchSnapshots: [],
  };
  window.__connectplayAudit = audit;

  const response = (payload, status = 200) => new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });

  const delayed = (payload, delay, signal, onAbort, status = 200) => new Promise((resolve, reject) => {
    if (signal?.aborted) {
      onAbort();
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }
    const timer = window.setTimeout(() => {
      signal?.removeEventListener("abort", abort);
      resolve(response(payload, status));
    }, delay);
    const abort = () => {
      window.clearTimeout(timer);
      onAbort();
      reject(new DOMException("Aborted", "AbortError"));
    };
    signal?.addEventListener("abort", abort, { once: true });
  });

  const streamSearch = (body, signal) => {
    audit.searches.push(body);
    const encoder = new TextEncoder();
    const counts = [128, 384, 896];
    const shares = [0.3125, 0.234375, 0.17578125, 0.1171875, 0.08203125, 0.078125];
    const points = [[1, 0], [0, 1], [-1, 0], [0, -1], [2, 1], [-2, 1]];
    let index = 0;
    let timer;
    let stopped = false;

    const stream = new ReadableStream({
      start(controller) {
        const abort = () => {
          if (stopped) return;
          stopped = true;
          window.clearTimeout(timer);
          audit.searchAborted += 1;
          controller.error(new DOMException("Aborted", "AbortError"));
        };
        signal?.addEventListener("abort", abort, { once: true });

        const send = () => {
          if (stopped) return;
          const simulations = counts[index];
          const candidates = points.map((point, candidateIndex) => ({
            point,
            visits: Math.round(simulations * shares[candidateIndex]),
            visitShare: shares[candidateIndex],
            valueBlack: 0.18 - candidateIndex * 0.04,
            prior: 0.12 - candidateIndex * 0.01,
          }));
          const payload = {
            source: "mcts-root-parallel-v1",
            rulesVersion: "rules-v1",
            simulations,
            workers: 4,
            elapsedMs: 90 + index * 210,
            valueBlack: 0.12 + index * 0.065,
            candidates,
            complete: index === counts.length - 1,
          };
          audit.searchSnapshots.push(payload);
          controller.enqueue(encoder.encode(`${JSON.stringify(payload)}\n`));
          index += 1;
          if (index === counts.length) {
            stopped = true;
            signal?.removeEventListener("abort", abort);
            controller.close();
          } else {
            timer = window.setTimeout(send, index === 1 ? 180 : 260);
          }
        };
        timer = window.setTimeout(send, 80);
      },
      cancel() {
        window.clearTimeout(timer);
      },
    });

    return Promise.resolve(new Response(stream, {
      status: 200,
      headers: { "Content-Type": "application/x-ndjson" },
    }));
  };

  window.fetch = (input, init = {}) => {
    const rawUrl = typeof input === "string" ? input : input.url;
    const path = new URL(rawUrl, window.location.href).pathname;
    if (path !== "/api/analyze" && path !== "/api/search/stream") {
      return nativeFetch(input, init);
    }

    const body = JSON.parse(init.body || "{}");
    if (path === "/api/analyze") {
      const ply = body.moves?.length ?? 0;
      audit.analyses.push(body);
      const candidates = [
        { point: [1, 0], score: 0.8, weight: 0.4, tags: ["develops"] },
        { point: [0, 1], score: 0.6, weight: 0.3, tags: ["blocks_win"] },
        { point: [-1, 0], score: 0.4, weight: 0.2, tags: ["develops"] },
      ];
      return delayed(
        { source: "heuristic-v1", valueBlack: ply === 0 ? -0.9 : 0.7, candidates },
        ply === 0 ? 550 : 70,
        init.signal,
        () => { audit.analysisAborted += 1; },
      );
    }

    return streamSearch(body, init.signal);
  };
})();
"""


def install_mocks(page: Page) -> None:
    page.add_init_script(MOCK_ANALYSIS_AND_SEARCH)


def collect_browser_errors(page: Page) -> list[str]:
    errors: list[str] = []
    page.on(
        "console",
        lambda message: errors.append(f"console: {message.text}")
        if message.type == "error"
        else None,
    )
    page.on("pageerror", lambda error: errors.append(f"page: {error}"))
    return errors


def wait_for_ply(page: Page, ply: int) -> None:
    page.wait_for_function(
        "(expected) => document.querySelector('.position-summary strong')?.textContent === String(expected)",
        arg=ply,
    )


def current_ply(page: Page) -> int:
    return int(page.locator(".position-summary strong").first.text_content() or "-1")


def canvas_view(page: Page) -> dict[str, float]:
    canvas = page.locator(".board-canvas")
    bounds = canvas.bounding_box()
    if bounds is None:
        raise AssertionError("board canvas has no bounds")
    return {
        **bounds,
        "origin_x": float(canvas.get_attribute("data-origin-x") or "nan"),
        "origin_y": float(canvas.get_attribute("data-origin-y") or "nan"),
        "scale": float(canvas.get_attribute("data-scale") or "nan"),
    }


def click_board_point(page: Page, x: int, y: int, expected_ply: int) -> None:
    view = canvas_view(page)
    page.locator(".board-canvas").click(
        position={
            "x": view["origin_x"] + x * view["scale"],
            "y": view["origin_y"] - y * view["scale"],
        }
    )
    wait_for_ply(page, expected_ply)


def assert_canvas_is_drawn(page: Page) -> None:
    colors = page.locator(".board-canvas").evaluate(
        """(canvas) => {
          const context = canvas.getContext('2d');
          const { width, height } = canvas;
          const pixels = context.getImageData(0, 0, width, height).data;
          const colors = new Set();
          const stride = Math.max(4, Math.floor((width * height) / 5000) * 4);
          for (let index = 0; index < pixels.length; index += stride) {
            colors.add(`${pixels[index]}:${pixels[index + 1]}:${pixels[index + 2]}`);
            if (colors.size > 10) break;
          }
          return colors.size;
        }"""
    )
    if colors < 3:
        raise AssertionError(f"canvas appears blank: only {colors} sampled colors")


def assert_heatmap_is_drawn(page: Page) -> None:
    canvas = page.locator(".board-canvas")
    count = int(canvas.get_attribute("data-heatmap-count") or "0")
    if count < 1:
        raise AssertionError("analysis heatmap has no candidates")
    warm_pixels = canvas.evaluate(
        """(canvas) => {
          const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
          let warm = 0;
          for (let index = 0; index < pixels.length; index += 12) {
            const red = pixels[index];
            const green = pixels[index + 1];
            const blue = pixels[index + 2];
            if (red > 175 && red - green > 22 && red - blue > 28) warm += 1;
          }
          return warm;
        }"""
    )
    if warm_pixels < 30:
        raise AssertionError(f"analysis heatmap pixels are missing: sampled {warm_pixels}")


def assert_layout(page: Page, mobile: bool) -> None:
    result = page.evaluate(
        """(mobile) => {
          const rect = (selector) => {
            const value = document.querySelector(selector)?.getBoundingClientRect();
            return value && { left: value.left, top: value.top, right: value.right, bottom: value.bottom };
          };
          const overlap = (a, b) => a && b &&
            Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
            Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
          const topbar = rect('.topbar');
          const workspace = rect('.workspace');
          const board = rect('.board-stage');
          const panel = rect('.analysis-panel');
          const clippedControls = [...document.querySelectorAll('button')]
            .filter((button) => {
              const style = getComputedStyle(button);
              return style.display !== 'none' && button.clientWidth > 0 && button.scrollWidth > button.clientWidth + 1;
            })
            .map((button) => button.textContent.trim() || button.getAttribute('aria-label'));
          return {
            pageOverflow: document.documentElement.scrollWidth > window.innerWidth ||
              document.body.scrollWidth > window.innerWidth,
            panelOverflow: document.querySelector('.analysis-panel').scrollWidth >
              document.querySelector('.analysis-panel').clientWidth + 1,
            topbarOverflow: document.querySelector('.topbar').scrollWidth >
              document.querySelector('.topbar').clientWidth + 1,
            topbarOverlap: overlap(topbar, workspace),
            primaryOverlap: overlap(board, panel),
            wrongAxis: mobile ? Math.abs(board.bottom - panel.top) > 1 : Math.abs(board.right - panel.left) > 1,
            clippedControls,
          };
        }""",
        mobile,
    )
    failures = [name for name, failed in result.items() if failed and name != "clippedControls"]
    if result["clippedControls"]:
        failures.append(f"clippedControls={result['clippedControls']}")
    if failures:
        raise AssertionError(f"layout check failed: {', '.join(failures)}")


def verify_pan_and_zoom(page: Page) -> None:
    before = canvas_view(page)
    page.mouse.move(before["x"] + before["width"] * 0.45, before["y"] + before["height"] * 0.45)
    page.mouse.wheel(0, -420)
    page.wait_for_function(
        "(scale) => Number(document.querySelector('.board-canvas').dataset.scale) > scale",
        arg=before["scale"],
    )
    zoomed = canvas_view(page)
    if zoomed["scale"] > 72.01:
        raise AssertionError(f"zoom exceeded maximum scale: {zoomed['scale']}")

    start_x = zoomed["x"] + zoomed["width"] * 0.7
    start_y = zoomed["y"] + zoomed["height"] * 0.55
    page.mouse.move(start_x, start_y)
    page.mouse.down()
    page.mouse.move(start_x - 65, start_y + 35, steps=5)
    page.mouse.up()
    page.wait_for_function(
        "(origin) => Math.abs(Number(document.querySelector('.board-canvas').dataset.originX) - origin) > 20",
        arg=zoomed["origin_x"],
    )
    if current_ply(page) < 0:
        raise AssertionError("panning corrupted the position")

    page.get_by_role("button", name="棋盘居中").click()
    centered = canvas_view(page)
    if abs(centered["origin_x"] - centered["width"] / 2) > 1:
        raise AssertionError("center control did not restore the horizontal origin")
    if abs(centered["origin_y"] - centered["height"] / 2) > 1:
        raise AssertionError("center control did not restore the vertical origin")


def verify_search(page: Page) -> None:
    if page.get_by_role("button", name="开始搜索", exact=True).count():
        raise AssertionError("manual search button is still present")
    if page.get_by_label("模拟次数").count() or page.get_by_label("并发进程").count():
        raise AssertionError("manual search tuning controls are still present")

    page.get_by_role("button", name="对弈", exact=True).click()
    page.locator(".search-status.is-idle").wait_for()
    searches_before = page.evaluate("window.__connectplayAudit.searches.length")
    page.get_by_role("button", name="分析", exact=True).click()
    page.wait_for_function(
        "(count) => window.__connectplayAudit.searches.length > count",
        arg=searches_before,
    )
    page.locator(".search-status.is-running").wait_for()
    page.wait_for_function(
        "Number(document.querySelector('.search-live strong')?.textContent.replaceAll(',', '')) >= 128"
    )
    first_count = int(
        (page.locator(".search-live strong").first.text_content() or "0").replace(",", "")
    )
    page.wait_for_function(
        "(count) => Number(document.querySelector('.search-live strong')?.textContent.replaceAll(',', '')) > count",
        arg=first_count,
    )

    payload: dict[str, Any] = page.evaluate("window.__connectplayAudit.searches.at(-1)")
    if set(payload) != {"record"}:
        raise AssertionError(f"automatic search exposed manual tuning fields: {payload}")
    if payload.get("record", {}).get("rules", {}).get("version") != "rules-v1":
        raise AssertionError(f"search record violates frozen contract: {payload}")
    if page.locator(".candidate-list button").count() < 1:
        raise AssertionError("progressive search has no Top-N candidates")
    assert_heatmap_is_drawn(page)


def verify_terminal_play(page: Page) -> None:
    page.get_by_label("连子数").get_by_role("button", name="4", exact=True).click()
    wait_for_ply(page, 0)
    page.get_by_role("button", name="棋盘居中").click()
    sequence = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0)]
    for ply, point in enumerate(sequence, start=1):
        click_board_point(page, point[0], point[1], ply)
    page.get_by_text("黑方胜", exact=True).wait_for()

    view = canvas_view(page)
    page.locator(".board-canvas").click(
        position={"x": view["origin_x"] + 4 * view["scale"], "y": view["origin_y"]}
    )
    page.wait_for_timeout(150)
    if current_ply(page) != 7:
        raise AssertionError("terminal position accepted another move")

    page.get_by_role("button", name="撤销").click()
    wait_for_ply(page, 6)
    page.get_by_role("button", name="重做").click()
    wait_for_ply(page, 7)
    page.get_by_role("button", name="撤销").click()
    wait_for_ply(page, 6)


def verify_touch_drag(page: Page) -> None:
    before = canvas_view(page)
    client = page.context.new_cdp_session(page)
    start_x = before["x"] + before["width"] * 0.72
    start_y = before["y"] + before["height"] * 0.52
    point = {"x": start_x, "y": start_y, "id": 1, "radiusX": 2, "radiusY": 2}
    client.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [point]})
    moved = {**point, "x": start_x - 58, "y": start_y + 28}
    client.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [moved]})
    client.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_function(
        "(origin) => Math.abs(Number(document.querySelector('.board-canvas').dataset.originX) - origin) > 20",
        arg=before["origin_x"],
    )
    if current_ply(page) != 1:
        raise AssertionError("touch drag was misinterpreted as a move")

    after_drag = canvas_view(page)
    cancel_point = {
        "x": after_drag["x"] + after_drag["width"] * 0.8,
        "y": after_drag["y"] + after_drag["height"] * 0.7,
        "id": 2,
        "radiusX": 2,
        "radiusY": 2,
    }
    client.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [cancel_point]})
    client.send("Input.dispatchTouchEvent", {"type": "touchCancel", "touchPoints": []})
    page.wait_for_timeout(50)
    if current_ply(page) != 1:
        raise AssertionError("cancelled touch was misinterpreted as a move")
    client.detach()


def verify_desktop(page: Page, url: str, output: Path) -> None:
    install_mocks(page)
    errors = collect_browser_errors(page)
    page.goto(url, wait_until="domcontentloaded")
    page.locator(".board-canvas").wait_for(state="visible")
    wait_for_ply(page, 0)
    assert_canvas_is_drawn(page)
    assert_layout(page, mobile=False)

    click_board_point(page, 0, 0, 1)
    page.wait_for_function("window.__connectplayAudit.analysisAborted >= 1")
    page.wait_for_function(
        "document.querySelector('.evaluation-scale span:nth-child(2)')?.textContent === '0.70'"
    )
    page.get_by_role("button", name="撤销").click()
    wait_for_ply(page, 0)
    page.get_by_role("button", name="重做").click()
    wait_for_ply(page, 1)

    verify_pan_and_zoom(page)
    verify_terminal_play(page)
    verify_search(page)
    assert_layout(page, mobile=False)
    assert_canvas_is_drawn(page)
    if errors:
        raise AssertionError(f"browser errors: {errors}")
    output.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output), full_page=True)


def verify_mobile(page: Page, url: str, output: Path) -> None:
    install_mocks(page)
    errors = collect_browser_errors(page)
    page.goto(url, wait_until="domcontentloaded")
    page.locator(".board-canvas").wait_for(state="visible")
    wait_for_ply(page, 0)
    assert_layout(page, mobile=True)
    assert_canvas_is_drawn(page)

    view = canvas_view(page)
    page.touchscreen.tap(view["x"] + view["origin_x"], view["y"] + view["origin_y"])
    wait_for_ply(page, 1)
    verify_touch_drag(page)

    page.wait_for_function(
        "Number(document.querySelector('.search-live strong')?.textContent.replaceAll(',', '')) >= 128"
    )
    assert_heatmap_is_drawn(page)

    record_display = page.locator(".record-section").evaluate("(node) => getComputedStyle(node).display")
    if record_display == "none":
        raise AssertionError("mobile layout hides import/export controls")
    page.get_by_role("button", name="导入", exact=True).scroll_into_view_if_needed()
    if not page.get_by_role("button", name="导入", exact=True).is_visible():
        raise AssertionError("mobile import control is not reachable")
    if not page.get_by_role("button", name="导出", exact=True).is_visible():
        raise AssertionError("mobile export control is not reachable")
    page.locator(".analysis-panel").evaluate("(node) => { node.scrollTop = 0; }")
    assert_layout(page, mobile=True)
    if errors:
        raise AssertionError(f"browser errors: {errors}")
    output.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output), full_page=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--desktop", type=Path, default=Path("/tmp/connectplay-desktop.png"))
    parser.add_argument("--mobile", type=Path, default=Path("/tmp/connectplay-mobile.png"))
    args = parser.parse_args()

    with sync_playwright() as playwright:
        browser: Browser = playwright.chromium.launch(headless=True)
        desktop = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        verify_desktop(desktop, args.url, args.desktop)
        mobile = browser.new_page(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            has_touch=True,
            is_mobile=True,
        )
        verify_mobile(mobile, args.url, args.mobile)
        browser.close()

    print(f"desktop screenshot: {args.desktop}")
    print(f"mobile screenshot: {args.mobile}")


if __name__ == "__main__":
    main()
