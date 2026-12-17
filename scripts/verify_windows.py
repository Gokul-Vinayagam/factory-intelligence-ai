"""Exercise the packaged executable, not the developer Python installation."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from playwright.sync_api import sync_playwright

from core.config import ROOT
from ingestion.files import csv_template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--source", action="store_true", help="Developer-only launcher smoke test")
    parser.add_argument("--output", type=Path, default=ROOT / "tests/results/windows")
    args = parser.parse_args()
    if not args.exe and not args.source:
        parser.error("Supply --exe, or --source for a developer smoke test")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    command = [str(args.exe.resolve())] if args.exe else [sys.executable, "-m", "desktop.launcher"]
    env = dict(os.environ)
    for name in ["PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"]:
        env.pop(name, None)
    if args.source:
        env["PYTHONPATH"] = str(ROOT)
    elif os.name == "nt":
        system = Path(os.environ["SystemRoot"])
        env["PATH"] = str(system / "System32") + os.pathsep + str(system)
    processes = []
    with tempfile.TemporaryDirectory(prefix="factory-windows-acceptance-") as folder:
        folder = Path(folder)
        working, data = folder / "unrelated-working-directory", folder / "persistent-data"
        working.mkdir()
        data.mkdir()
        with (output / "self-test.log").open("w", encoding="utf-8") as log:
            subprocess.run(
                [*command, "--self-test", "--report", str(output / "self-test.json")],
                env=env,
                cwd=working,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=240,
                check=True,
            )
        self_test = json.loads((output / "self-test.json").read_text(encoding="utf-8"))
        assert self_test["passed"] and (args.source or self_test["frozen"])

        def stop(process):
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        check=True,
                        capture_output=True,
                    )
                else:
                    process.terminate()
                process.wait(timeout=30)

        with (output / "application.log").open("w", encoding="utf-8") as log:

            def start():
                ready = data / "launcher.json"
                ready.unlink(missing_ok=True)
                process = subprocess.Popen(
                    [*command, "--no-browser", "--data-dir", str(data)],
                    env=env,
                    cwd=working,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                processes.append(process)
                for _ in range(180):
                    if process.poll() is not None:
                        raise RuntimeError(
                            "Executable exited before readiness; inspect application.log"
                        )
                    try:
                        state = json.loads(ready.read_text(encoding="utf-8"))
                        with httpx.Client(trust_env=False, timeout=5) as client:
                            client.get(state["api_url"] + "/health").raise_for_status()
                        return process, state
                    except (OSError, ValueError, httpx.HTTPError):
                        time.sleep(1)
                raise RuntimeError("Executable readiness timeout")

            external = []
            try:
                process, state = start()
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True)
                    context = browser.new_context(
                        viewport={"width": 1440, "height": 1000}, service_workers="block"
                    )

                    def route(request):
                        if urlsplit(request.request.url).hostname in {
                            "127.0.0.1",
                            "localhost",
                            "::1",
                        }:
                            request.continue_()
                        else:
                            external.append(request.request.url)
                            request.abort()

                    context.route("**/*", route)
                    page = context.new_page()
                    page.goto(state["url"])
                    page.get_by_text("Latest incident records", exact=True).wait_for(timeout=60000)
                    page.get_by_text("AI Breakdown Copilot", exact=True).click()
                    page.get_by_role("button", name="Find supporting evidence", exact=True).click()
                    page.get_by_text("Source records & historical actions", exact=True).wait_for(
                        timeout=60000
                    )
                    assert page.get_by_test_id("stException").count() == 0
                    page.get_by_text("Log New Incident", exact=True).click()
                    page.get_by_text("Import existing records", exact=True).click()
                    page.get_by_label("Choose a CSV or JSON file", exact=True).locator(
                        "input[type=file]"
                    ).set_input_files(
                        {
                            "name": "sample.csv",
                            "mimeType": "text/csv",
                            "buffer": csv_template().encode(),
                        }
                    )
                    page.get_by_role("button", name="Preview import", exact=True).click()
                    page.get_by_text("Ready to import 1 record(s).", exact=True).wait_for(
                        timeout=30000
                    )
                    page.get_by_text(
                        "I reviewed the records and their source labels", exact=True
                    ).click()
                    page.get_by_role("button", name="Import reviewed records", exact=True).click()
                    page.get_by_text(
                        "Imported 1 record(s). They are now searchable.", exact=True
                    ).wait_for(timeout=30000)
                    page.get_by_label("Machine model", exact=True).fill("WINDOWS-ACCEPTANCE")
                    page.get_by_label("Observed symptom", exact=True).fill(
                        "Synthetic packaged application observation"
                    )
                    page.get_by_label("Documented root cause", exact=True).fill(
                        "Synthetic verification scenario"
                    )
                    page.get_by_label("Historical actions (one per line)", exact=True).fill(
                        "Documented synthetic verification only."
                    )
                    page.get_by_label("Components (comma separated)", exact=True).fill(
                        "test fixture"
                    )
                    page.get_by_label("Keywords (comma separated)", exact=True).fill("verification")
                    page.get_by_role("button", name="Save incident", exact=True).click()
                    page.get_by_text("This record is now searchable.", exact=False).wait_for(
                        timeout=30000
                    )
                    page.get_by_text("Incident Explorer", exact=True).click()
                    page.get_by_role("button", name="Next page", exact=True).click()
                    page.get_by_text("Page 2 of 6", exact=False).wait_for(timeout=30000)
                    page.get_by_label(
                        "Search symptoms, causes, components or incident IDs", exact=True
                    ).fill("IMPORT-EXAMPLE")
                    page.get_by_label(
                        "Search symptoms, causes, components or incident IDs", exact=True
                    ).press("Enter")
                    page.get_by_text("1 shown", exact=False).wait_for(timeout=30000)
                    page.get_by_text("Page 1 of 1", exact=False).wait_for(timeout=30000)
                    page.get_by_text("Analytics", exact=True).click()
                    page.get_by_text("Historical downtime trend", exact=True).wait_for(
                        timeout=30000
                    )
                    page.get_by_text("System Health", exact=True).click()
                    page.get_by_text("Offline SQLite mode.", exact=False).wait_for(timeout=30000)
                    assert page.get_by_test_id("stException").count() == 0
                    page.screenshot(path=str(output / "windows-health.png"), full_page=True)
                    browser.close()
                with httpx.Client(base_url=state["api_url"], trust_env=False, timeout=30) as api:
                    assert api.get("/health").json()["database"]["count"] == 502
                    assert api.get("/analytics").json()["count"] == 502
                    assert api.post("/search", json={"query": "spindel vibratoin"}).json()["hits"]
                    assert not api.post("/ask", json={"query": "Explain medieval poetry"}).json()[
                        "matched"
                    ]
                stop(process)
                backup = subprocess.run(
                    [
                        *command,
                        "--data-dir",
                        str(data),
                        "--backup",
                        str(folder / "packaged-backup.db"),
                    ],
                    env=env,
                    cwd=working,
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=240,
                )
                assert json.loads(backup.stdout)["records"] == 502
                process, state = start()
                with httpx.Client(base_url=state["api_url"], trust_env=False, timeout=30) as api:
                    assert api.get("/health").json()["database"]["count"] == 502
                    assert api.get("/analytics").json()["count"] == 502
                    assert api.get("/incidents/IMPORT-EXAMPLE").json()["synthetic_data"]
                    records = api.get("/incidents", params={"limit": 1000}).json()["incidents"]
                    assert any(row["machine_model"] == "WINDOWS-ACCEPTANCE" for row in records)
                assert not external, external
                blocked = data / "network-attempts.log"
                assert not blocked.exists() or not blocked.read_text(encoding="utf-8").strip()
                result = {
                    "passed": True,
                    "packaged_executable": bool(args.exe),
                    "platform": sys.platform,
                    "all_six_pages": True,
                    "ui_logging": True,
                    "ui_import": True,
                    "hash_search": True,
                    "no_match": True,
                    "process_restart": True,
                    "backup_command": True,
                    "persisted_records": 502,
                    "browser_pagination_and_filter_reset": True,
                    "external_network_attempts": [],
                    "python_removed_from_child_path": bool(args.exe and os.name == "nt"),
                    "self_test": self_test,
                }
                (output / "windows-verification.json").write_text(
                    json.dumps(result, indent=2) + "\n", encoding="utf-8"
                )
                print(json.dumps(result, indent=2))
            finally:
                for process in processes:
                    stop(process)


if __name__ == "__main__":
    main()
