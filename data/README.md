# SYNTHETIC dataset

All maintenance incident records supplied with this project are synthetic and were generated for software demonstration and evaluation. They do not represent verified industrial maintenance records.

500 incidents are balanced across four machine categories (125 each). Twenty
hand-authored scenarios have 25 variations each. Seed 42 controls operating
context, severity and lognormal downtime variation; dates and model names are
demonstrative. There are not 500 independent root causes. Frequency does not
represent industrial prevalence. Source records contain empty embeddings;
ingestion generates vectors in batches of 50 and caches them by model identity.
Astra stores the vector as `$vector` and normal metadata as document fields.

`python -m scripts.validate_data` checks schemas, labels, balance, IDs and
fingerprints. Generation reuses the existing data unless `--force` is supplied.
`statistics.json` and `sample.json` are generated from the same records.
User-added `synthetic_data=false` means user-supplied, not independently verified.
