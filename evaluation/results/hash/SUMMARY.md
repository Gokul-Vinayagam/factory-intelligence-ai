# Measured retrieval regression

Provider: `hash:word12-v1:384`. 500 SYNTHETIC records; 40 positive questions and 10 out-of-domain negatives.

| Metric | Measured value |
|---|---:|
| recall_at_1 | 0.0972 |
| recall_at_3 | 0.2916 |
| recall_at_5 | 0.4860 |
| hit_rate_at_3 | 1.0000 |
| mrr_at_5 | 1.0000 |
| filter_correctness | 1.0000 |
| no_match_accuracy | 1.0000 |
| positive_match_rate | 1.0000 |
| latency_mean_ms | 24.3364 |
| latency_p95_ms | 66.3100 |

Recall divides retrieved relevant IDs by ALL labeled relevant IDs; Hit Rate does not. MRR is truncated at five.
Filtered variants share scenario templates. This is not an independent industrial benchmark or a subjective answer-quality evaluation.
No-match negatives are out of domain; hard in-domain abstention remains unvalidated. Empty-result filter checks are vacuously true; inspect positive_match_rate.
Corpus embeddings are precomputed; latency includes query embedding and cache writes. Timings vary by host. No live Astra or production-performance claim.

![Measured metrics](benchmark.svg)
