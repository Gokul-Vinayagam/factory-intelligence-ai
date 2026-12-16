"""Verify a disposable Compose deployment; requires Docker and dev/browser dependencies."""

import json
import subprocess
import uuid
from urllib.parse import urlsplit

import httpx
from playwright.sync_api import sync_playwright

from core.config import ROOT


def main():
    if (ROOT / ".env").exists():
        raise RuntimeError("Run Docker acceptance from a clean checkout without a custom .env")
    project = "factory-check-" + uuid.uuid4().hex[:12]
    compose = ["docker", "compose", "--project-name", project]
    result = ROOT / "tests/results/docker-runtime.json"
    result.unlink(missing_ok=True)

    def run(*args):
        subprocess.run([*compose, *args], cwd=ROOT, check=True)

    try:
        run("up", "--build", "--detach", "--wait", "--wait-timeout", "180")
        network = json.loads(
            subprocess.check_output(["docker", "network", "inspect", project + "_local"])
        )[0]
        assert network["Internal"]
        for service in ("backend", "dashboard"):
            identifier = subprocess.check_output(
                [*compose, "ps", "--quiet", service], cwd=ROOT, text=True
            ).strip()
            container = json.loads(subprocess.check_output(["docker", "inspect", identifier]))[0]
            assert set(container["NetworkSettings"]["Networks"]) == {project + "_local"}
        with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=30) as api:
            health = api.get("/health").raise_for_status().json()
            assert health["offline_mode"] and health["database"]["count"] == 500
            assert health["embedding_provider"] == "hash"
            assert health["llm_provider"] == "deterministic"
            assert (
                api.post("/search", json={"query": "CNC spindle bearing vibration"})
                .raise_for_status()
                .json()["hits"]
            )
            answer = (
                api.post("/ask", json={"query": "CNC spindle bearing vibration"})
                .raise_for_status()
                .json()
            )
            assert answer["matched"] and answer["citations"]
            assert (
                not api.post("/ask", json={"query": "Explain medieval poetry"})
                .raise_for_status()
                .json()["matched"]
            )
            row = api.get("/incidents/SYN-0001").raise_for_status().json()
            for key in ["created_at", "embedding_model"]:
                row.pop(key, None)
            row.update(
                incident_id="DOCKER-RESTART", symptom="Synthetic container persistence verification"
            )
            assert api.post("/incidents", json=row).status_code == 201
            imported = {
                **row,
                "incident_id": "DOCKER-IMPORT",
                "symptom": "Synthetic container import verification",
            }
            preview = (
                api.post("/incidents/import", json={"incidents": [imported]})
                .raise_for_status()
                .json()
            )
            assert preview["ready"] and preview["inserted"] == 0
            assert (
                api.post("/incidents/import", json={"incidents": [imported], "dry_run": False})
                .raise_for_status()
                .json()["inserted"]
                == 1
            )
            run("restart", "backend")
            run("up", "--detach", "--wait", "--wait-timeout", "180")
            run(
                "up",
                "--detach",
                "--force-recreate",
                "--no-deps",
                "--wait",
                "--wait-timeout",
                "180",
                "backend",
            )
            assert (
                api.get("/incidents/DOCKER-RESTART").raise_for_status().json()["symptom"]
                == row["symptom"]
            )
            assert api.get("/health").raise_for_status().json()["database"]["count"] == 502
        for arguments in [
            ["create", "--output", "runtime/check-backup.db"],
            ["restore", "runtime/check-backup.db", "--output", "runtime/check-restored.db"],
            ["verify", "runtime/check-restored.db"],
        ]:
            checked = subprocess.run(
                [*compose, "exec", "-T", "backend", "python", "-m", "scripts.backup", *arguments],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            assert json.loads(checked.stdout)["records"] == 502
        external = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
            context = browser.new_context(service_workers="block")

            def route(request):
                if urlsplit(request.request.url).hostname in {"localhost", "127.0.0.1", "::1"}:
                    request.continue_()
                else:
                    external.append(request.request.url)
                    request.abort()

            context.route("**/*", route)
            page = context.new_page()
            page.goto("http://127.0.0.1:8501")
            page.get_by_text("Latest incident records", exact=True).wait_for(timeout=30000)
            page.get_by_text("AI Breakdown Copilot", exact=True).click()
            page.get_by_role("button", name="Find supporting evidence").click()
            page.get_by_text("Source records & historical actions", exact=True).wait_for(
                timeout=30000
            )
            browser.close()
        assert not external, external
        result.parent.mkdir(parents=True, exist_ok=True)
        result.write_text(
            json.dumps(
                {
                    "passed": True,
                    "build": True,
                    "backend_api": True,
                    "import_preview_commit": True,
                    "dashboard_browser": True,
                    "container_restart": True,
                    "container_recreated": True,
                    "application_network_isolated": True,
                    "persisted_records": 502,
                    "backup_restore_verified": True,
                    "browser_external_requests": external,
                },
                indent=2,
            )
            + "\n"
        )
        print(result.read_text())
    except Exception:
        subprocess.run([*compose, "ps"], cwd=ROOT, check=False)
        subprocess.run([*compose, "logs", "--no-color", "--tail", "50"], cwd=ROOT, check=False)
        raise
    finally:
        # Only this invocation's uniquely named disposable project is removed.
        subprocess.run([*compose, "down", "--volumes"], cwd=ROOT, check=False)


if __name__ == "__main__":
    main()
