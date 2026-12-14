"""Capture real UI pages; starts and stops the local backend and dashboard."""

import subprocess
import sys
import time

import httpx
from playwright.sync_api import sync_playwright

from core.config import ROOT


def main():
    target = ROOT / "assets/screenshots"
    target.mkdir(parents=True, exist_ok=True)
    (ROOT / "runtime").mkdir(exist_ok=True)
    processes = []
    with (ROOT / "runtime/capture.log").open("w") as output:
        try:
            for command in [
                [sys.executable, "-m", "scripts.run_backend"],
                [
                    sys.executable,
                    "-m",
                    "streamlit",
                    "run",
                    "streamlit_app.py",
                    "--server.port=8501",
                    "--server.address=127.0.0.1",
                    "--browser.serverAddress=127.0.0.1",
                ],
            ]:
                processes.append(subprocess.Popen(command, cwd=ROOT, stdout=output, stderr=output))
            for port, path in [(8000, "/health"), (8501, "/_stcore/health")]:
                for _ in range(100):
                    try:
                        httpx.get(
                            f"http://127.0.0.1:{port}{path}", trust_env=False
                        ).raise_for_status()
                        break
                    except httpx.HTTPError:
                        time.sleep(0.2)
                else:
                    raise RuntimeError("Server readiness failed; see runtime/capture.log")
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
                context = browser.new_context(
                    viewport={"width": 1440, "height": 1050},
                    record_video_dir=str(ROOT / "runtime/video"),
                    record_video_size={"width": 960, "height": 700},
                )
                page = context.new_page()
                page.goto("http://127.0.0.1:8501")
                page.get_by_text("Latest incident records", exact=True).wait_for(timeout=30000)
                page.wait_for_timeout(1000)
                page.screenshot(path=str(target / "overview.png"), full_page=True)
                page.get_by_text("AI Breakdown Copilot", exact=True).click()
                page.get_by_role("button", name="Find supporting evidence").click()
                page.get_by_text("Source records & historical actions", exact=True).wait_for(
                    timeout=30000
                )
                page.wait_for_timeout(500)
                page.screenshot(path=str(target / "copilot.png"), full_page=True)
                page.get_by_text("Analytics", exact=True).click()
                page.get_by_text("Historical downtime trend", exact=True).wait_for()
                page.wait_for_timeout(500)
                page.screenshot(path=str(target / "analytics.png"), full_page=True)
                video = page.video
                context.close()
                video.save_as(str(ROOT / "assets/demo.webm"))
                mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
                page = mobile.new_page()
                page.goto("http://127.0.0.1:8501")
                page.get_by_text("Latest incident records", exact=True).wait_for(timeout=30000)
                page.screenshot(path=str(target / "mobile.png"), full_page=True)
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth+1"), (
                    "Mobile overflow"
                )
                mobile.close()
                browser.close()
            print("Captured real desktop and mobile screenshots and interaction video")
        finally:
            for process in processes:
                process.terminate()
            for process in processes:
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
