"""Opt-in browser acceptance: real built UI + real API/store, offline provider only.

Run separately from pytest; Playwright is a test-only environment dependency.
No existing user data or real model endpoint is used.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend" / "tests"))
from test_backend_tcp import BACKEND, server, wait_state  # noqa: E402

FRONTEND = BACKEND.parent / "frontend"
SUBJECT = "A red circle on a blue background"


@contextmanager
def preview(port):
    process = subprocess.Popen(
        ["node", "tests/browser-preview.mjs", str(port)],
        cwd=FRONTEND,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        assert process.stdout is not None
        for line in process.stdout:
            if line.startswith("BROWSER_TEST_ORIGIN="):
                yield line.strip().split("=", 1)[1]
                break
        else:
            raise AssertionError("Production preview failed to start")
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def begin(page, origin):
    page.goto(origin)
    expect(page.get_by_text("No saved runs yet.")).to_be_visible()
    expect(page.get_by_role("button", name="Generate painting")).to_be_disabled()
    subject = page.get_by_label("Painting subject")
    subject.focus()
    subject.press("Tab")
    expect(page.get_by_role("button", name="Use suggested subject")).to_be_focused()
    assert page.get_by_role("button", name="Use suggested subject").evaluate(
        "e => getComputedStyle(e).outlineStyle !== 'none'"
    )
    subject.fill(SUBJECT)
    page.get_by_role("button", name="Generate painting").click()
    page.wait_for_url("**/runs/*")
    return "/api" + urlparse(page.url).path.replace("/runs/", "/v1/runs/")


def no_preview(page):
    text = page.locator("body").inner_text().lower()
    for marker in ("mock preview", "mock run", "backend example:", "model example:"):
        assert marker not in text
    assert page.locator('a[href="/states"]').count() == 0


def layout(page, out):
    for width in (1440, 1200, 900, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        page.locator(".real-run-workspace").wait_for()
        assert page.evaluate(
            """() => document.documentElement.scrollWidth <= innerWidth + 1
            && [...document.querySelectorAll('.real-run-workspace,.execution-inspector')]
            .every(e => e.getBoundingClientRect().right <= innerWidth + 1)"""
        ), f"Page overflows at {width}px"
        expect(page.get_by_role("button", name="Download PNG")).to_be_visible()
        expect(page.get_by_role("button", name="Export ZIP")).to_be_visible()
        page.get_by_role("button", name="Activity", exact=True).click()
        rows = page.locator(".event-list .event-item:visible")
        expect(rows.first).to_be_visible()
        if rows.count() == 1:
            # A final page containing only the terminal event is valid.
            page.get_by_role("navigation", name="Activity pagination").get_by_role(
                "button", name="Previous", exact=True
            ).click()
        assert rows.count() > 1
        page.get_by_role("button", name="Feedback", exact=True).focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("button", name="Feedback", exact=True)).to_have_attribute("aria-pressed", "true")
        page.screenshot(path=str(out / f"workspace-{width}.png"), full_page=True)
        no_preview(page)
    page.set_viewport_size({"width": 1440, "height": 900})


def run_browser(browser, root, out, *, cancel=False):
    with server(root) as (client, _, gate, port), preview(port) as origin:
        context = browser.new_context(
            viewport={"width": 1440, "height": 900}, accept_downloads=True
        )
        errors = []
        outside = []
        posts = []
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))

        def guard(route):
            url = route.request.url
            if not url.startswith(origin + "/"):
                outside.append(url)
                route.abort()
                return
            if route.request.method == "POST":
                posts.append(urlparse(url).path)
            route.continue_()

        context.route("**/*", guard)
        try:
            path = begin(page, origin)
            wait_state(client, path, round_two=True)
            expect(page.get_by_role("button", name="Stop generation")).to_be_enabled()
            expect(page.get_by_role("button", name="Export ZIP")).to_be_disabled()
            expect(page.get_by_alt_text("Original saved painting, round 1")).to_be_visible()
            timing = page.get_by_role("region", name="Model request timing")
            expect(timing).to_be_visible()
            expect(timing).to_contain_text("Waiting for provider response")
            expect(timing).to_contain_text("Attempt 1 / 4")
            if cancel:
                page.get_by_role("button", name="Stop generation").click()
                page.get_by_role("button", name="Keep generating").click()
                assert client.get(path).json()["status"] == "running"
                page.get_by_role("button", name="Stop generation").click()
                page.get_by_role("button", name="Confirm stop").click()
                assert wait_state(client, path)["stop_reason"] == "cancelled_by_user"
                expect(page.locator(".incomplete-notice")).to_contain_text("Cancelled by user")
                assert posts == ["/api/v1/runs", path + "/cancel"]
                page.screenshot(path=str(out / "cancelled.png"), full_page=True)
            else:
                gate.touch()
                assert wait_state(client, path)["status"] == "completed"
                expect(page.get_by_alt_text("Original saved painting, round 2")).to_be_visible()
                expect(page.get_by_text("History drained", exact=True)).to_be_visible()
                expect(timing).to_have_count(0)
                page.get_by_role("button", name="Feedback", exact=True).click()
                expect(page.locator(".score-decision")).to_contain_text("STOP")
                page.get_by_role("button", name="Logs", exact=True).click()
                expect(page.locator(".conversation-entry").first).to_be_visible()
                page.get_by_role("button", name="Previous", exact=True).click()
                expect(page.locator(".conversation-entry").first).to_be_visible()
                page.get_by_role("button", name="Metrics", exact=True).click()
                expect(page.locator(".metrics-panel")).to_contain_text("Committed metrics snapshot")
                page.get_by_role("button", name="Compare rounds").click()
                expect(page.locator(".real-comparison img")).to_have_count(2)
                page.get_by_role("button", name="Close comparison").click()
                with page.expect_download() as downloaded:
                    page.get_by_role("button", name="Download PNG").click()
                assert Path(downloaded.value.path()).read_bytes() == client.get(
                    path + "/rounds/2/image"
                ).content
                with page.expect_download() as downloaded:
                    page.get_by_role("button", name="Export ZIP").click()
                with ZipFile(downloaded.value.path()) as archive:
                    assert archive.read("round_002.png") == client.get(
                        path + "/rounds/2/image"
                    ).content
                # Verify the named, focusable controls and actual design token contrast.
                assert page.get_by_role("button", name="Download PNG").evaluate(
                    "e => e.getBoundingClientRect().height >= 44"
                )
                assert page.evaluate("""() => {
                    const css=getComputedStyle(document.documentElement);
                    const lum=s=>{const a=s.trim().slice(1).match(/../g).map(x=>parseInt(x,16)/255);return a.map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((n,x,i)=>n+x*[.2126,.7152,.0722][i],0);};
                    const contrast=(a,b)=>{const x=lum(css.getPropertyValue(a)),y=lum(css.getPropertyValue(b));return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);};
                    return [["--text","--surface"],["--muted","--surface"],["--primary","--background"],["--warning","--surface"],["--error","--surface"]].every(([a,b])=>contrast(a,b)>=4.5)&&contrast("--focus","--surface")>=3;
                }""")
                layout(page, out)
                page.get_by_role("link", name="Run history", exact=True).click()
                expect(page.get_by_role("button", name="Open run")).to_be_visible()
                page.get_by_role("button", name="Open run").click()
                expect(page.get_by_alt_text("Original saved painting, round 2")).to_be_visible()
                page.get_by_role("button", name="Reconnect events").click()
                expect(page.get_by_text("History drained", exact=True)).to_be_visible()
                assert posts == ["/api/v1/runs"]
                # A backend health failure must not create fabricated records or allow start.
                page.route("**/api/health", lambda route: route.abort())
                page.goto(origin)
                expect(page.get_by_text("Backend: disconnected", exact=True).first).to_be_visible()
                page.get_by_label("Painting subject").fill(SUBJECT)
                expect(page.get_by_role("button", name="Generate painting")).to_be_disabled()
                assert posts == ["/api/v1/runs"]
                page.unroute("**/api/health")
                page.goto(origin + "/states")
                expect(page.get_by_text("Page not found", exact=True)).to_be_visible()
            no_preview(page)
            assert not errors, errors
            assert not outside, outside
        finally:
            context.close()


def main():
    out = Path(os.environ["BROWSER_EVIDENCE_DIR"])
    out.mkdir(parents=True, exist_ok=True)
    executable = shutil.which("google-chrome") or shutil.which("chromium")
    assert executable, "CI browser not available"
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True)
        try:
            base = Path(temp)
            (base / "complete").mkdir()
            (base / "cancel").mkdir()
            run_browser(browser, base / "complete" / "runs", out)
            run_browser(browser, base / "cancel" / "runs", out, cancel=True)
        finally:
            browser.close()
    print(
        "Browser acceptance passed: real API, offline provider, original downloads, "
        "responsive layouts, cancellation, no external browser requests."
    )


if __name__ == "__main__":
    main()
