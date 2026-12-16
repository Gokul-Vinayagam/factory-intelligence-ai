"""Reproduce a small development regression, not industrial diagnostic accuracy."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from backend.schemas.models import SearchRequest
from backend.services.container import Service
from core.config import ROOT, Settings
from scripts.seed import seed

CASES = ROOT / "evaluation/query_assistance_cases.json"


def evaluate_cases(engine):
    rows = []
    for case in json.loads(CASES.read_text()):
        hits = engine.retrieve(SearchRequest(query=case["query"]))
        causes = [h.incident.root_cause for h in hits]
        expected = case["expected_root_cause"]
        correct = expected in causes[:3] if expected else not hits
        rows.append({**case, "retrieved_causes": causes, "correct": correct})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "evaluation/results/query-assistance/after.json"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        service = Service(
            Settings(
                _env_file=None,
                database_provider="sqlite",
                embedding_provider="hash",
                llm_provider="deterministic",
                offline_mode=True,
                sqlite_path=Path(folder) / "incidents.db",
                embedding_cache=Path(folder) / "vectors.db",
            )
        )
        seed(service)
        rows = evaluate_cases(service.engine)
        report = {
            "scope": "16 hand-authored development cases; not an independent benchmark",
            "provider": service.embedder.identity,
            "dataset_sha256": hashlib.sha256(
                (ROOT / "data/synthetic/incidents.jsonl").read_bytes()
            ).hexdigest(),
            "cases_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
            "passed": sum(r["correct"] for r in rows),
            "total": len(rows),
            "rows": rows,
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Query assistance regression: {report['passed']}/{report['total']} passed")
    for row in rows:
        if not row["correct"]:
            print("FAILED", row["query"], row["retrieved_causes"])
    if not all(r["correct"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
