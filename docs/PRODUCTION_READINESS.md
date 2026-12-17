# Production readiness gates

Supported scope: local, single-user maintenance evidence review. The application
is an aid to a qualified technician; it does not control machines or establish
safe repair procedures. Feature count and code coverage do not establish industrial
reliability. No 10/10 production certification is claimed.

## Engineering checks

The current executed results and CI links are maintained in [PROJECT_STATUS.md](../PROJECT_STATUS.md).
Tests cover local database persistence, offline operation, grounded answers,
input errors, source citations, backup validation and recovery. The interface
uses source labels, plain-text incident details and explicit evidence limitations.
Exported CSV text is escaped against common spreadsheet formula prefixes.
Local snapshots refuse overwrites and validate record/vector consistency.

## Gates that need factory-specific evidence

| Gate | Required evidence before wider deployment | Current status |
|---|---|---|
| Real records | Authorized, anonymized records with technician-reviewed causes/actions | Preview-first local import available; real records still not supplied |
| Search reliability | Unseen positive, ambiguous and no-match questions; false-match and missed-match rates | Development regressions only |
| Decision usefulness | Technician review of citations, conflicting evidence and recommended investigation | Not field-tested |
| Capacity | Representative record volume, concurrent users and acceptable response times | Five-minute, two-worker, 2,500-record synthetic HTTP/recovery check passed; no target-hardware, long-duration or factory SLO qualification |
| Recovery operations | Scheduled backups, separate protected copy, measured restore time and responsible owner | Live snapshot and abrupt-restart recovery measured in the HTTP check; operational schedule/owner not established |
| Security | Review on target machines, OS account permissions and backup protection | Bounded code/tests; no independent security audit |
| Shared access | Authentication, authorization, audit requirements and deployment review | Single-user localhost scope; shared/network deployment not approved |
| Platform acceptance | Installation, offline startup and recovery on actual target OS/hardware | Linux and Windows Server runner checks passed; user's Windows Smart App Control blocks the unsigned preview; Windows 11 enforcement/macOS remain unverified |

## Suggested supervised pilot

1. Preserve the synthetic corpus separately and collect approved, labeled records.
2. Have a technician write evaluation questions before tuning vocabulary or thresholds.
3. Record correct matches, missed cases and inappropriate matches, including plausible
   questions for faults absent from the corpus. Agree acceptance thresholds with the owner.
4. Run a restore drill and verify known incident IDs in the recovered application.
5. Review every answer during the pilot. Do not treat similarity scores, repeated
   templates or three matching records as independent proof of a diagnosis.

Never upload private incident data to GitHub or enable external providers automatically.

## Full-history correctness

SQLite reports now aggregate the full matching history with a consistent read
snapshot. Explorer performs database-wide literal search and deterministic sorting,
returns exact matching counts and paginates 100 records at a time. Tests use 1,205
records, verify older entries beyond the former 1,000-record limit, and check a
concurrent write cannot produce mixed totals within one summary. These are bounded
correctness tests; they do not close the capacity or field-validation gates above.
