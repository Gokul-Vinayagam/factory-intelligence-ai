"""One-file desktop entry point. All persistent state lives outside the bundle."""

import argparse
import ipaddress
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path


def bundle_root():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def configure_environment(data_dir, api_port):
    data_dir = Path(data_dir).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ.update(
        {
            "OFFLINE_MODE": "true",
            "DATABASE_PROVIDER": "sqlite",
            "EMBEDDING_PROVIDER": "hash",
            "EMBEDDING_DIMENSION": "384",
            "SIMILARITY_THRESHOLD": "0.32",
            "LLM_PROVIDER": "deterministic",
            "SQLITE_PATH": str(data_dir / "incidents.db"),
            "EMBEDDING_CACHE": str(data_dir / "embeddings.db"),
            "BACKEND_URL": f"http://127.0.0.1:{api_port}",
            "API_WRITE_KEY": "",
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
            "STREAMLIT_SERVER_ADDRESS": "127.0.0.1",
            "STREAMLIT_BROWSER_SERVER_ADDRESS": "127.0.0.1",
        }
    )
    os.environ.pop("FACTORY_CONTAINER_NETWORK", None)
    notices = bundle_root() / "third_party_licenses"
    if notices.is_dir():
        shutil.copytree(notices, data_dir / "licenses", dirs_exist_ok=True)
    project_license = bundle_root() / "LICENSE"
    if project_license.is_file():
        (data_dir / "licenses").mkdir(exist_ok=True)
        shutil.copyfile(project_license, data_dir / "licenses/PROJECT-LICENSE.txt")
    os.chdir(bundle_root())
    return data_dir


def block_external_network(log_path):
    def local(host):
        if isinstance(host, bytes):
            host = host.decode("ascii", errors="replace")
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
            with Path(log_path).open("a", encoding="utf-8") as stream:
                stream.write(f"Blocked {event}: {host}\n")
            raise OSError("Desktop offline mode blocks external network requests")

    sys.addaudithook(guard)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def self_test(report_path):
    from backend.schemas.models import ImportRequest, IncidentInput, SearchRequest
    from backend.services.container import Service
    from database.backup import copy_snapshot
    from scripts.seed import seed

    service = Service()
    assert seed(service)["inserted"] == 500
    answer = service.engine.answer(SearchRequest(query="spindel vibratoin"))
    assert answer.matched and answer.citations and answer.answer_provider == "deterministic"
    assert not service.engine.answer(SearchRequest(query="Explain medieval poetry")).matched
    original = service.repository.get("SYN-0001").model_dump(
        exclude={"embedding", "embedding_model", "created_at"}
    )
    original.update(incident_id="EXE-SELFTEST", symptom="Synthetic executable persistence check")
    service.insert(IncidentInput(**original))
    original.update(incident_id="EXE-IMPORT", symptom="Synthetic executable import check")
    request = ImportRequest(incidents=[original])
    assert service.import_incidents(request)["ready"]
    assert service.import_incidents(request.model_copy(update={"dry_run": False}))["inserted"] == 1
    restarted = Service()
    assert restarted.engine.answer(SearchRequest(query="EXE-SELFTEST")).citations == [
        "EXE-SELFTEST"
    ]
    folder = service.settings.sqlite_path.parent
    backup = folder / "self-test-backup.db"
    assert copy_snapshot(service.settings.sqlite_path, backup)["records"] == 502
    restored = folder / "self-test-restored.db"
    assert copy_snapshot(backup, restored)["records"] == 502
    restored_service = Service(service.settings.model_copy(update={"sqlite_path": restored}))
    assert restored_service.repository.get("EXE-IMPORT")
    result = {
        "passed": True,
        "frozen": bool(getattr(sys, "frozen", False)),
        "hash_search": True,
        "deterministic_answers": True,
        "no_match": True,
        "import": True,
        "backup_restore": True,
        "persisted_records": 502,
    }
    if report_path:
        Path(report_path).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


def run_app(data_dir, api_port, ui_port, no_browser):
    import uvicorn
    from streamlit.web import bootstrap

    from backend.api.main import app, get_service
    from scripts.seed import seed

    service = get_service()
    if service.repository.health()["count"] == 0:
        seed(service)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=api_port, access_log=False))
    api_thread = threading.Thread(target=server.run, daemon=True)
    api_thread.start()
    url = f"http://127.0.0.1:{ui_port}"
    ready_path = data_dir / "launcher.json"
    ready_path.unlink(missing_ok=True)

    def ready():
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(180):
            try:
                with opener.open(f"http://127.0.0.1:{api_port}/health", timeout=2):
                    pass
                with opener.open(url + "/_stcore/health", timeout=2):
                    pass
                ready_path.write_text(
                    json.dumps(
                        {
                            "api_url": f"http://127.0.0.1:{api_port}",
                            "url": url,
                            "pid": os.getpid(),
                            "data_dir": str(data_dir),
                        }
                    ),
                    encoding="utf-8",
                )
                print(
                    f"\nREADY: {url}\nRecords: {data_dir}\nClose this console window to stop the app.\n",
                    flush=True,
                )
                if not no_browser:
                    webbrowser.open(url)
                return
            except OSError:
                time.sleep(1)
        print("Startup timed out. Please keep the console output for troubleshooting.", flush=True)

    threading.Thread(target=ready, daemon=True).start()
    flags = {
        "server.address": "127.0.0.1",
        "server.port": ui_port,
        "server.headless": True,
        "server.fileWatcherType": "none",
        "browser.serverAddress": "127.0.0.1",
        "browser.gatherUsageStats": False,
        "global.developmentMode": False,
    }
    bootstrap.load_config_options(flags)
    try:
        bootstrap.run(str(bundle_root() / "streamlit_app.py"), False, [], flags)
    finally:
        server.should_exit = True
        api_thread.join(timeout=5)
        ready_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--backup",
        type=Path,
        help="Save a verified snapshot to a new file without launching the dashboard",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Verify a disposable store without touching your records",
    )
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report_path = args.report.resolve() if args.report else None
    backup_path = args.backup.resolve() if args.backup else None
    if args.self_test:
        with tempfile.TemporaryDirectory(prefix="factory-exe-test-") as temporary:
            configure_environment(temporary, 8000)
            block_external_network(Path(temporary) / "network-attempts.log")
            self_test(report_path)
        return
    directory = (
        args.data_dir or Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "FactoryIntelligenceAI"
    )
    api_port, ui_port = free_port(), free_port()
    while ui_port == api_port:
        ui_port = free_port()
    directory = configure_environment(directory, api_port)
    block_external_network(directory / "network-attempts.log")
    if backup_path:
        from database.backup import copy_snapshot

        print(json.dumps(copy_snapshot(directory / "incidents.db", backup_path), indent=2))
        return
    print("Factory Intelligence AI — offline Windows edition\nStarting local services…", flush=True)
    run_app(directory, api_port, ui_port, args.no_browser)


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    main()
