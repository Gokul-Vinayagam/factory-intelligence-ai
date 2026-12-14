# Factory Intelligence AI — verification and publication status

Updated: 14 December 2026 (Asia/Kolkata).

## Permanent architecture

SQLite is the primary persistent database. Normal local operation requires no
internet, external authentication, API keys, cloud database or external LLM.
All six Streamlit pages use local FastAPI, hash embeddings and deterministic
answers from retrieved evidence. MiniLM and cloud adapters remain optional;
cloud adapters are rejected by the default offline mode.

## Executed verification

Verification used a fresh, isolated Python 3.12.16 virtual environment on Linux.
Installed `requirements.lock` and `requirements-dev.txt` with pip; `pip check`
reported no broken requirements. No system-site-packages were inherited.

| Check | Observed result |
|---|---|
| Complete automated suite | **65 passed**, one upstream Starlette/httpx deprecation warning |
| Core statement coverage | **491 / 514 statements = 95.53%**, displayed as 96% by pytest |
| Ruff lint and formatting | Passed |
| Bundled dataset validation | Passed, 500 synthetic incidents |
| API endpoints, validation, filtering, errors and citations | Passed automated tests |
| All six local dashboard pages | Passed AppTest and real Chromium acceptance |
| Hash search and deterministic answers with external services disabled | Passed without API keys or accounts |
| UI incident entry and separate backend-process restart | Passed; **501** records retained, including the new incident |
| No-close-match fallback | Passed automated and browser/API acceptance |
| External networking during acceptance | Server non-loopback DNS/connect and external browser requests denied; **zero attempts observed** |
| 50-question hash evaluation | Rerun; Hit Rate@3 1.0, MRR@5 1.0, filter correctness 1.0, no-match accuracy 1.0 |
| Local MiniLM loader and artifact integrity | Mock-tested; **real weights absent, inference unverified** |
| Docker build | Passed on GitHub's Ubuntu 24.04 runner |
| Docker host access, dashboard and volume persistence | Fix under verification; original internal-only port mappings were unreachable |
| Docker configuration | Inspected; Compose YAML and internal-network, loopback-port and volume assertions passed |
| Target-platform disconnected installation | Documented; no Windows/macOS or clean air-gapped installation claimed |
| Optional cloud adapters | Mock-tested only; disabled for standalone acceptance |

Coverage is scoped to `backend`, `core`, `database`, `embeddings` and `rag`;
it is not whole-repository or branch coverage. Dashboard behavior is checked
separately. Offline acceptance uses Python server audit hooks and browser routing,
not an OS-wide firewall. Browser dependencies were prepared while connected before
runtime verification. No paid API or model download was used.

Evidence: [pytest output](tests/results/pytest.txt), [JUnit](tests/results/junit.xml),
[offline acceptance](tests/results/offline-runtime.json),
[publication checks](tests/results/publication-checks.json) and
[measured evaluation](evaluation/results/hash/SUMMARY.md). The template-linked
benchmark is a regression check, not independent industrial diagnostic accuracy.

## Repository readiness and publishing

- Preserved all five existing commits in a verified pre-publication Git bundle.
- Added contribution and change-history documents; retained the MIT license,
  screenshots, demo recording, dataset, application modules and existing tests.
- Improved setup instructions and ignore rules; kept CI coverage and offline checks.
- Scanned all historical tracked blobs for common credential patterns and private
  home paths. No matches, tracked local databases/venvs/secrets or identical nonempty
  tracked files were found. This is a bounded review, not a guarantee against every
  possible secret format. Reviewed the synthetic-data presentation and capture source.
- Public destination created: https://github.com/Gokul-Vinayagam/factory-intelligence-ai
- Published branch: `main`. All original source commits were imported unchanged
  through a verified bundle and a successful GitHub workflow. Publication uses
  forward commits; no history was rewritten or force-pushed.
- The import workflow completed successfully: [run 49214257310](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49214257310).
  The original verified source commit is `4d396d54c1c938e625fcf07beacde4e1c1bb3f28`.
- GitHub Actions: quality workflow includes tests, coverage, browser acceptance,
  evaluation and Docker build/runtime/persistence checks. The quality run is
  **pending at this publication commit**; no passing quality badge is claimed.
  Runner compatibility was fixed by pinning Ubuntu 24.04. On that runner, all 65
  tests and six-page offline acceptance passed. Container port publication exposed
  an internal-network limitation; a fixed-destination gateway now preserves app
  isolation while making localhost access available.

## Remaining limitations

Real MiniLM inference needs prepared local weights and semantic dependencies.
Docker acceptance is running on GitHub after correcting host port publication.
The previous run built healthy containers but could not reach their host ports.
The app provides historical evidence, not validated failure forecasts or automatic
machine control. Default single-user local operation is the supported acceptance scope.
Preserve `runtime/` during upgrades; it contains user-added records.

## History provenance

An earlier workspace reset removed the original unsaved tree and Git objects.
The supplied five-commit history records meaningful recovery milestones, not
fabricated original commits. Historical transient test or MiniLM results are not
substituted for the executed verification above. Publication preserves this history.
