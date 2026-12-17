"""Audit Authenticode signatures of a PyInstaller EXE and its bundled binaries.

Build-time only: never executes the application or changes Windows policies.
Signature validity is not a Smart App Control enforcement test.
"""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from collections import Counter
from pathlib import Path, PureWindowsPath


def safe_member(name):
    path = PureWindowsPath(name)
    if path.drive or path.root or ".." in path.parts or ":" in name:
        raise ValueError("Unsafe archive member")
    return Path(*path.parts)


def release_allowed(rows):
    return (
        len(rows) > 1
        and rows[0]["name"] == "Factory-Intelligence-AI.exe"
        and all(row["status"] == "Valid" for row in rows)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Authenticode verification must run on Windows")
    from PyInstaller.archive.readers import CArchiveReader

    exe = args.exe.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="factory-signature-audit-") as temporary:
        folder = Path(temporary)
        archive = CArchiveReader(str(exe))
        files = [{"name": exe.name, "path": str(exe)}]
        for name, entry in archive.toc.items():
            if entry[-1] != "b" and PureWindowsPath(name).suffix.lower() not in {
                ".exe",
                ".dll",
                ".pyd",
            }:
                continue
            payload = archive.extract(name)
            # PyInstaller can label data files as 'b' too. Audit PE binaries,
            # including extensionless ones, rather than fonts/JSON/assets.
            if not payload.startswith(b"MZ"):
                continue
            destination = folder / "payload" / safe_member(name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(payload)
            files.append({"name": "payload/" + name.replace("\\", "/"), "path": str(destination)})
        manifest = folder / "files.json"
        signatures = folder / "signatures.json"
        manifest.write_text(json.dumps(files), encoding="utf-8")
        script = Path(__file__).resolve().parents[1] / "packaging/audit-signatures.ps1"
        subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-File",
                str(script),
                "-Manifest",
                str(manifest),
                "-Output",
                str(signatures),
            ],
            check=True,
            timeout=300,
        )
        rows = json.loads(signatures.read_text(encoding="utf-8-sig"))
        if [row["name"] for row in rows] != [file["name"] for file in files]:
            raise ValueError("Incomplete or reordered signature audit")
    report = {
        "file": exe.name,
        "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
        "all_signatures_valid": release_allowed(rows),
        "smart_app_control_enforcement_tested": False,
        "binaries_checked": len(rows),
        "valid_signatures": sum(row["status"] == "Valid" for row in rows),
        "wrapper_status": rows[0]["status"],
        "signature_status_counts": dict(Counter(row["status"] for row in rows)),
        "files": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as stream:
            stream.write(f"all_signatures_valid={str(report['all_signatures_valid']).lower()}\n")
    print(json.dumps({k: v for k, v in report.items() if k != "files"}, indent=2))


if __name__ == "__main__":
    main()
