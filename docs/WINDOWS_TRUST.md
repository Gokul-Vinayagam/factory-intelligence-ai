# Windows distribution and code signing policy

## Current blocker

The owner reported that Windows Smart App Control blocked Windows preview 2.
That release is unsigned. Its functional tests passed on Windows Server 2022,
but that runner did not test Smart App Control enforcement on Windows 11.
The block is unresolved. A checksum proves file integrity, not publisher trust.

The [Windows audit of preview 2](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49957176427)
checked **326 native binaries: 247 NotSigned, 79 Valid**. The outer EXE is NotSigned.
The input checksum matched the published download. Full per-file results:
[windows-trust-preview2.json](../tests/results/windows-trust-preview2.json).
This is signature evidence, not a diagnosis of the exact blocked module on the
owner's PC; that requires the device's CodeIntegrity event details.

Microsoft recommends trusted code signing and testing every loaded binary under
Smart App Control. A self-signed certificate, renamed EXE, new icon or repackaging
does not establish public trust. This project does not alter Windows security
policies, install root certificates, or ask users to disable protection.

## Checks now required before publishing

- Read the final PyInstaller archive without running it. Extract native PE binaries
  into a temporary audit folder and check each one and the outer EXE using Windows
  `Get-AuthenticodeSignature`. Include each file's SHA-256 and observed status.
- Hold automated release publication unless the EXE and all extracted native
  binaries have valid signatures. An absent, failed or incomplete audit cannot
  authorize publication. Test-only artifacts remain available to maintainers.
- Keep functional tests separate from signature checks. Signature validity on a
  build runner does not prove Smart App Control acceptance on a customer device.
- Before claiming Windows 11 compatibility, exercise the signed artifact with
  Smart App Control enabled, including all pages, native dependencies, backup,
  logging/import and restart. Review CodeIntegrity events for blocked components.
  Do not claim a 10/10 production rating or mark this gate passed without evidence.

The dedicated **Audit Windows release signatures** workflow inspects the exact
reported release, pinned by its SHA-256, without rebuilding or executing it.
The regular Windows workflow audits future builds and holds unsigned releases.
An audit workflow succeeding means the audit completed; inspect its JSON results
to learn whether signatures are valid. The updated Windows workflow completed on
17 December 2026: functional checks passed and release publication was skipped
because 247 signatures were missing. [Observed run](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49957176520).
The full CI suite also passed: 126 tests, 95.58% core coverage, offline and Docker
restart checks with 502 records retained. These results do not resolve the trust blocker.

## Free options and their limits

The existing source distribution remains available. From an extracted checkout
on Windows with Python 3.12 already installed, use PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m desktop.launcher
```

These commands avoid activation scripts and use the same offline desktop launcher.
Initial dependency installation requires internet or a prepared wheelhouse; normal
runtime stays local. This is not a guaranteed Smart App Control workaround: native
dependencies may also be evaluated. If Windows blocks a component, record its name
and stop. See [offline setup](DEPLOYMENT.md) and [Windows usage](WINDOWS_EXE.md).

Free open-source signing may be available through the
[SignPath Foundation](https://signpath.org/apply). Approval is discretionary and
requires a qualifying project, ownership/reputation review, MFA and release approval.
Its rules restrict signing third-party binaries, so an approved wrapper alone may
not resolve every bundled dependency. No application has been submitted, no account
has been created, and no signing affiliation or eligibility is claimed.

For a maintainer's application review, the project is MIT-licensed, publicly hosted
at https://github.com/Gokul-Vinayagam/factory-intelligence-ai, has a Windows release,
and builds from Git history in GitHub Actions. It is an offline maintenance assistant
using SQLite, hash embeddings and deterministic evidence. Confirm dependency-license
eligibility, maintainer identity, MFA, reviewer/approver roles and signing coverage
before submitting. Never put signing keys, tokens or passwords in source or chat.

Signing is a build/distribution activity. It must not introduce a runtime account,
cloud dependency or transmission of incident data. The app has no runtime telemetry;
its desktop edition forces offline providers and loopback network access.

## Sources

- [Microsoft: signing for Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control)
- [Microsoft: test signatures and inspect CodeIntegrity logs](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/test-your-app-with-smart-app-control)
- [SignPath Foundation eligibility and limitations](https://signpath.org/terms)
