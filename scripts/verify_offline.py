"""Real localhost acceptance check with server egress and browser external requests denied.

Requires dev dependencies and a previously installed Playwright Chromium.
Uses temporary SQLite files; never modifies user incident data.
"""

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

GUARD = """
import ipaddress, os, sys
def local(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False
def guard(event, args):
    host = None
    if event == "socket.getaddrinfo":
        host = args[0]
    elif event == "socket.connect" and isinstance(args[1], tuple):
        host = args[1][0]
    if host is not None and not local(host):
        with open(os.environ["FACTORY_EGRESS_LOG"], "a") as f:
            f.write(event + " " + str(host) + "\\n")
        raise OSError("External networking disabled by acceptance test")
sys.addaudithook(guard)
"""


def ready(url):
    for _ in range(120):
        try:
            response = httpx.get(url, trust_env=False, timeout=2)
            response.raise_for_status()
            return response
        except httpx.HTTPError:
            time.sleep(0.2)
    raise RuntimeError("Local service did not become ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--capture-ui",
        action="store_true",
        help="Save screenshots from disposable synthetic acceptance data",
    )
    args = parser.parse_args()
    captures = ROOT / "assets/screenshots/v03"
    if args.capture_ui:
        captures.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        (folder / "sitecustomize.py").write_text(GUARD)
        egress = folder / "egress.log"
        env = {
            **os.environ,
            "PYTHONPATH": str(folder) + os.pathsep + str(ROOT),
            "FACTORY_EGRESS_LOG": str(egress),
            "OFFLINE_MODE": "true",
            "DATABASE_PROVIDER": "sqlite",
            "LLM_PROVIDER": "deterministic",
            "EMBEDDING_PROVIDER": "hash",
            "SQLITE_PATH": str(folder / "incidents.db"),
            "EMBEDDING_CACHE": str(folder / "vectors.db"),
            "BACKEND_URL": "http://127.0.0.1:8000",
            "FACTORY_BIND_HOST": "127.0.0.1",
            "API_WRITE_KEY": "",
            "ASTRA_DB_APPLICATION_TOKEN": "",
            "ASTRA_DB_API_ENDPOINT": "",
            "LLM_API_KEY": "",
        }
        processes = []
        external = []
        with (folder / "servers.log").open("w") as log:

            def start(command):
                process = subprocess.Popen(
                    [sys.executable, *command], env=env, cwd=ROOT, stdout=log, stderr=log
                )
                processes.append(process)
                return process

            try:
                backend = start(["-m", "scripts.run_backend"])
                start(["-m", "streamlit", "run", "streamlit_app.py"])
                initial = ready("http://127.0.0.1:8000/health").json()
                ready("http://127.0.0.1:8501/_stcore/health")
                assert initial["offline_mode"] and initial["database"]["count"] == 500
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
                    context = browser.new_context(
                        service_workers="block", viewport={"width": 1440, "height": 1000}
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
                    page.goto("http://127.0.0.1:8501")
                    page.get_by_text("Latest incident records", exact=True).wait_for(timeout=30000)
                    page.get_by_test_id("stDataFrame").locator("canvas").first.wait_for(
                        timeout=30000
                    )
                    if args.capture_ui:
                        page.set_viewport_size({"width": 1440, "height": 1280})
                        page.screenshot(path=str(captures / "overview.png"), full_page=True)
                        page.set_viewport_size({"width": 1440, "height": 1000})
                    page.get_by_text("AI Breakdown Copilot", exact=True).click()
                    page.get_by_role("button", name="Find supporting evidence").click()
                    page.get_by_text("Source records & historical actions", exact=True).wait_for(
                        timeout=30000
                    )
                    if args.capture_ui:
                        page.set_viewport_size({"width": 1440, "height": 1900})
                        page.screenshot(path=str(captures / "copilot.png"), full_page=True)
                        page.set_viewport_size({"width": 1440, "height": 1000})
                    with page.expect_download() as exported:
                        page.get_by_role("button", name="Save evidence brief", exact=True).click()
                    brief = Path(exported.value.path()).read_text()
                    assert "SYN-" in brief and "Provider: deterministic" in brief
                    page.get_by_label("What is happening?", exact=True).fill("spindel vibratoin")
                    page.get_by_role("button", name="Find supporting evidence").click()
                    page.get_by_text("Additional wording searched:", exact=False).wait_for(
                        timeout=30000
                    )
                    page.get_by_text("Log New Incident", exact=True).click()
                    page.get_by_text("Import existing records", exact=True).click()
                    content = (
                        csv_template()
                        .replace("spindle", "fixture")
                        .replace("vibration", "oscillation")
                        .replace("bearing", "mount")
                    )
                    page.get_by_label("Choose a CSV or JSON file", exact=True).locator(
                        "input[type=file]"
                    ).set_input_files(
                        {
                            "name": "acceptance.csv",
                            "mimeType": "text/csv",
                            "buffer": content.encode(),
                        }
                    )
                    page.get_by_role("button", name="Preview import", exact=True).click()
                    page.get_by_text("Ready to import 1 record(s).", exact=True).wait_for(
                        timeout=30000
                    )
                    assert page.get_by_role(
                        "button", name="Import reviewed records", exact=True
                    ).is_disabled()
                    page.get_by_text(
                        "I reviewed the records and their source labels", exact=True
                    ).click()
                    page.get_by_role("button", name="Import reviewed records", exact=True).click()
                    page.get_by_text(
                        "Imported 1 record(s). They are now searchable.", exact=True
                    ).wait_for(timeout=30000)
                    page.get_by_label("Machine model", exact=True).fill("OFFLINE-ACCEPTANCE")
                    page.get_by_label("Observed symptom", exact=True).fill(
                        "Spindle vibration increases at high speed"
                    )
                    page.get_by_label("Documented root cause", exact=True).fill(
                        "Spindle bearing wear"
                    )
                    page.get_by_label("Historical actions (one per line)", exact=True).fill(
                        "Qualified personnel documented an isolated synthetic inspection.\n![offline-text-check](https://example.invalid/must-not-load.png)"
                    )
                    page.get_by_label("Components (comma separated)", exact=True).fill(
                        "spindle bearing"
                    )
                    page.get_by_label("Keywords (comma separated)", exact=True).fill(
                        "spindle,vibration,bearing"
                    )
                    page.get_by_role("button", name="Save incident", exact=True).click()
                    page.get_by_text("This record is now searchable.", exact=False).wait_for(
                        timeout=30000
                    )
                    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False) as client:
                        records = client.get("/incidents", params={"limit": 1000}).json()[
                            "incidents"
                        ]
                        saved = next(
                            r for r in records if r["machine_model"] == "OFFLINE-ACCEPTANCE"
                        )
                        answer = client.post(
                            "/ask", json={"query": "CNC spindle bearing vibration"}
                        ).json()
                        assert answer["matched"] and answer["answer_provider"] == "deterministic"
                        for question in [
                            "Explain medieval poetry",
                            "Compressor blockchain timestamp mismatch",
                        ]:
                            assert not client.post("/ask", json={"query": question}).json()[
                                "matched"
                            ]
                        assisted = client.post("/ask", json={"query": "spindel vibratoin"}).json()
                        assert assisted["matched"] and assisted["evidence_status"] == "consistent"
                        assert assisted["query_adjustments"] and assisted["evidence_groups"]
                        assert not client.post(
                            "/ask", json={"query": "spindel vibratoin", "query_assistance": False}
                        ).json()["matched"]
                    backup = folder / "verified-backup.db"
                    for command in [
                        ["create", "--source", env["SQLITE_PATH"], "--output", str(backup)],
                        ["restore", str(backup), "--output", str(folder / "recovered.db")],
                    ]:
                        completed = subprocess.run(
                            [sys.executable, "-m", "scripts.backup", *command],
                            env=env,
                            cwd=ROOT,
                            capture_output=True,
                            text=True,
                            check=True,
                        )
                        assert json.loads(completed.stdout)["records"] == 502
                    backend.terminate()
                    backend.wait(timeout=10)
                    env["SQLITE_PATH"] = str(folder / "recovered.db")
                    start(["-m", "scripts.run_backend"])
                    health = ready("http://127.0.0.1:8000/health").json()
                    assert health["database"]["count"] == 502
                    assert (
                        httpx.get(
                            "http://127.0.0.1:8000/incidents/" + saved["incident_id"],
                            trust_env=False,
                        ).json()["machine_model"]
                        == "OFFLINE-ACCEPTANCE"
                    )
                    lookup = httpx.post(
                        "http://127.0.0.1:8000/ask",
                        json={"query": saved["incident_id"]},
                        trust_env=False,
                    ).json()
                    assert lookup["citations"] == [saved["incident_id"]]
                    imported = httpx.get(
                        "http://127.0.0.1:8000/incidents/IMPORT-EXAMPLE", trust_env=False
                    ).json()
                    assert (
                        imported["incident_id"] == "IMPORT-EXAMPLE" and imported["synthetic_data"]
                    )
                    assert lookup["historical_incidents"][0]["match_method"] == "incident_id"
                    page.get_by_text("Incident Explorer", exact=True).click()
                    page.get_by_role("button", name="Next page", exact=True).click()
                    page.get_by_text("Page 2 of 6", exact=False).wait_for(timeout=30000)
                    page.get_by_label(
                        "Search symptoms, causes, components or incident IDs", exact=True
                    ).fill(saved["incident_id"])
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
                    if args.capture_ui:
                        page.screenshot(path=str(captures / "health.png"), full_page=True)
                    mobile = browser.new_context(
                        viewport={"width": 390, "height": 844},
                        is_mobile=True,
                        service_workers="block",
                    )
                    mobile.route("**/*", route)
                    mobile_page = mobile.new_page()
                    mobile_page.goto("http://127.0.0.1:8501")
                    mobile_page.get_by_text("Latest incident records", exact=True).wait_for(
                        timeout=30000
                    )
                    mobile_page.get_by_test_id("stDataFrame").locator("canvas").first.wait_for(
                        timeout=30000
                    )
                    assert not mobile_page.evaluate(
                        "document.documentElement.scrollWidth > innerWidth + 1"
                    ), "Mobile document overflow"
                    if args.capture_ui:
                        mobile_page.screenshot(path=str(captures / "mobile.png"), full_page=True)
                    mobile.close()
                    browser.close()
                attempts = egress.read_text().splitlines() if egress.exists() else []
                assert not attempts, attempts
                assert not external, external
                result = {
                    "passed": True,
                    "embedding_provider": "hash",
                    "llm_provider": "deterministic",
                    "database": "sqlite",
                    "dashboard_pages": 6,
                    "ui_insert": True,
                    "ui_import_preview_commit": True,
                    "evidence_download": True,
                    "incident_markdown_rendered_as_text": True,
                    "mobile_overflow_check": True,
                    "verified_backup_restore_restart": True,
                    "backend_process_restart": True,
                    "persisted_records": 502,
                    "browser_pagination_and_filter_reset": True,
                    "no_match_fallback": True,
                    "assisted_query_and_raw_mode": True,
                    "evidence_groups": True,
                    "incident_id_lookup_after_restart": True,
                    "server_external_attempts": attempts,
                    "browser_external_requests": external,
                    "scope": "Python server socket audit denies non-loopback DNS/connect; browser routes deny external page requests. Real MiniLM weights and Docker not exercised.",
                }
                target = ROOT / "tests/results/offline-runtime.json"
                target.write_text(json.dumps(result, indent=2) + "\n")
                print(json.dumps(result, indent=2))
            except Exception:
                log.flush()
                print((folder / "servers.log").read_text()[-3000:])
                raise
            finally:
                for process in processes:
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=10)


if __name__ == "__main__":
    main()
