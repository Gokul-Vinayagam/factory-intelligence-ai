Download **Factory-Intelligence-AI.exe** for Windows x64. Python, SQLite, the dashboard,
hash embeddings and synthetic demo data are bundled. No API key or internet connection
is required during normal operation.

Code signing policy: https://github.com/Gokul-Vinayagam/factory-intelligence-ai/blob/main/docs/WINDOWS_TRUST.md
The earlier unsigned preview was blocked by Smart App Control on the owner's PC.
New automated releases require a passing signature audit of the EXE and its native
payload. Signature validity does not establish Windows 11 enforcement compatibility;
that target-device test remains a separate gate.

Double-click the executable, wait for the local dashboard to open, and keep its console
window open while using the app. Close that window when finished. Records persist in
`%LOCALAPPDATA%\FactoryIntelligenceAI` and are retained between launches. The executable
unpacks runtime files to a temporary directory; first launch can take a little time.

Verification: the packaged executable is tested on a Windows Server 2022 x64 runner,
with Python removed from the child PATH, all six browser pages, logging/import, hash
search, no-match fallback and 502 records retained after process restart. A disposable
self-test also checks backup/restore. External socket requests and browser requests
are blocked during acceptance. This is not physical Windows 10/11 PC certification.

Inspect windows-trust.json for this artifact's actual signature status and verify
the published SHA-256 checksum. Do not disable Windows security protections.

Optional verification: run `Factory-Intelligence-AI.exe --self-test` from a terminal.
This uses a temporary test database and does not modify your saved records.
