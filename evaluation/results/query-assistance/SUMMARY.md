# Targeted offline search regression

Measured on the same 500 synthetic records, hash embedding identity
`hash:word12-v1:384`, and default 0.32 similarity threshold.

| Development cases | Before | After |
|---|---:|---:|
| 8 symptom queries and 2 incident-ID queries | 2/10 | 10/10 |
| 6 missing-ID, unrelated or unfamiliar-symptom queries | 5/6 | 6/6 |
| Total | 7/16 | 16/16 |

[Before](before.json) was executed against commit
`5a0ff2bfe8a00b4ca3453e2e7f33422bdc76cde3` before modifying retrieval.
[After](after.json) uses the upgraded engine. Reports include each result and
SHA-256 hashes of the unchanged corpus and case file. Success means the expected
cause appears in the first three results, or no result for a negative case.
ID identity, hard filters and evidence composition are tested separately in pytest.

These hand-authored cases guided development. They are deliberately small and
are not held-out industrial diagnostic accuracy, exhaustive typo coverage or
proof of general in-domain abstention. The explicit vocabulary covers only its
listed wording; unrelated questions with overlapping fault terms may still match.
The existing 50-question template-linked regression also retains Hit@3, MRR@5,
filter correctness and no-match accuracy of 1.0.

Reproduce from the repository root:

```bash
python -m evaluation.query_assistance
```

All 16 cases also run in pytest with socket networking blocked. No records were
regenerated, no model changed and no threshold was lowered for this upgrade.
