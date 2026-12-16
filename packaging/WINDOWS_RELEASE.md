Download **Factory-Intelligence-AI.exe** for Windows x64. Python, SQLite, the dashboard,
hash embeddings and synthetic demo data are bundled. No API key or internet connection
is required during normal operation.

Double-click the executable, wait for the local dashboard to open, and keep its console
window open while using the app. Close that window when finished. Records persist in
`%LOCALAPPDATA%\FactoryIntelligenceAI` and are retained between launches. The executable
unpacks runtime files to a temporary directory; first launch can take a little time.

Verification: the packaged executable is tested on a Windows Server 2022 x64 runner,
with Python removed from the child PATH, all six browser pages, logging/import, hash
search, no-match fallback and 502 records retained after process restart. A disposable
self-test also checks backup/restore. External socket requests and browser requests
are blocked during acceptance. This is not physical Windows 10/11 PC certification.

The executable is unsigned: no code-signing certificate was supplied. Verify the
published SHA-256 checksum. Windows may display an unrecognized-publisher warning;
do not disable antivirus or other security protections.

Optional verification: run `Factory-Intelligence-AI.exe --self-test` from a terminal.
This uses a temporary test database and does not modify your saved records.
