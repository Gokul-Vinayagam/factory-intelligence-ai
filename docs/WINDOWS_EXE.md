# Single-file Windows edition

> **Known Windows distribution blocker:** the owner reported Smart App Control
> blocking preview 2. The EXE is unsigned; passing functional tests did not establish
> Windows 11 trust. See [code signing policy and free options](WINDOWS_TRUST.md).
> Do not disable protection to run this preview. A replacement trusted EXE is not yet available.

The Windows build bundles Python, FastAPI, Streamlit, SQLite, hash embeddings and
the 500 synthetic demonstration records into `Factory-Intelligence-AI.exe`.
No Python installation, API key, external account or model download is needed to run it.
It is a local browser application launched by one executable, not an installer.

## Run and verify

1. Download [Factory-Intelligence-AI.exe](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/download/v0.4.0-windows.2/Factory-Intelligence-AI.exe)
   from [verified Windows preview 2](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/tag/v0.4.0-windows.2).
2. Double-click it and allow time for the bundled runtime to unpack. Keep the console
   window open. The dashboard opens in your normal browser at a localhost address.
3. Ask `CNC spindle bearing vibration` in the copilot and inspect the cited records.
   Ask `Explain medieval poetry` to check the no-close-match response.
4. Log a clearly labeled synthetic test incident. Close the console, launch the same
   executable again and find that incident in Incident Explorer.
5. Review Analytics and System Health. Do not delete the persistent data folder.

Records and the embedding cache are saved under
`%LOCALAPPDATA%\FactoryIntelligenceAI`, outside the executable's extraction folder.
Deleting/replacing only the executable does not delete those records. Open one copy
at a time. Source and Docker installations keep their existing separate data paths.

Optional disposable verification from PowerShell in the download folder:

```powershell
.\Factory-Intelligence-AI.exe --self-test
Get-FileHash .\Factory-Intelligence-AI.exe -Algorithm SHA256
.\Factory-Intelligence-AI.exe --backup .\maintenance-backup.db
```

The backup command saves a verified SQLite snapshot and refuses to overwrite an
existing destination. Alternatively, close the app and copy the entire persistent
data folder to a protected backup location. No Python installation is needed.

The self-test uses a temporary database, checks search/answers/no-match/import and
backup/restore, and leaves your saved records untouched. Compare the checksum with
`SHA256SUMS.txt` in the same release. `--no-browser`, `--data-dir PATH` and
`--report PATH` are available for controlled testing.

## Scope and security

This edition deliberately supports offline hash mode. Optional cloud adapters and
large MiniLM/PyTorch dependencies are not included. Use the source distribution for
locally prepared semantic weights. The stored embedding identity remains protected.
Both servers bind to loopback; a Python socket audit blocks non-loopback runtime
connections. Browser requests are separately checked during packaged acceptance.

This build is unsigned because no signing certificate was supplied. Windows may
show an unrecognized-publisher warning. Do not disable antivirus/security protection;
review the release origin and checksum first. No administrator privileges are required.
Project and bundled dependency notices are copied into the local data folder's
`licenses` directory. Temporary runtime files are unpacked at each launch.

The build workflow uses a Windows Server 2022 x64 runner and tests the actual frozen
executable, from an unrelated working directory and with Python removed from its PATH.
It checks all six dashboard pages, UI logging/import, search/fallback, and data after
terminating and restarting the executable. This is not a physical Windows 10/11 PC
or ARM64 test. Check the release evidence and PROJECT_STATUS.md for observed results.

Observed on 17 December 2026 (Asia/Kolkata): the Windows build and packaged acceptance
passed for source `15541b82a8773a5c083a820d429736a4157734d3`. All checks above passed,
including the backup command, 502 persisted records and zero external request attempts.
The executable is 136,544,286 bytes (130.2 MiB); SHA-256:
`97874ac3cfcba4eb70fbab5a2144ab8449444349bffa81b2bc169d3ad9206dfd`.

## Reproduce the build

On Windows x64 with Python 3.12, from a clean checkout:

```powershell
python -m pip install -r requirements.lock -r packaging/requirements-build.txt
python -m PyInstaller --clean --noconfirm packaging/windows.spec
python -m playwright install chromium --only-shell
python -m scripts.verify_windows --exe dist/Factory-Intelligence-AI.exe
```

Build-time dependency downloads require connectivity. Normal executable runtime does
not. PyInstaller is not a cross-compiler: Windows executables are built on Windows.
Reference: https://pyinstaller.org/en/stable/operating-mode.html
