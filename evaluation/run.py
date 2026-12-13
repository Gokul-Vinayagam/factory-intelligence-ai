import argparse
import csv
import hashlib
import json
import platform
import statistics
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from backend.schemas.models import Filters, SearchRequest
from backend.services.container import Service
from core.config import ROOT, Settings
from scripts.seed import seed


def evaluate(engine, cases):
    rows = []
    for case in cases:
        filters = Filters(**case["filters"])
        start = perf_counter()
        hits = engine.retrieve(SearchRequest(query=case["query"], filters=filters, top_k=5))
        elapsed = (perf_counter() - start) * 1000
        retrieved = [h.incident.incident_id for h in hits]
        relevant = set(case["expected_incident_ids"])
        ranks = [idx + 1 for idx, key in enumerate(retrieved) if key in relevant]
        row = {
            "id": case["id"],
            "kind": case["metadata"]["kind"],
            "retrieved_ids": ";".join(retrieved),
            "relevant_count": len(relevant),
            "latency_ms": round(elapsed, 3),
            "filter_correct": all(filters.matches(h.incident) for h in hits),
            "hit_rate_3": int(bool(set(retrieved[:3]) & relevant)),
            "reciprocal_rank": 1 / min(ranks) if ranks else 0,
            "no_match_correct": not hits if not relevant else bool(hits),
        }
        for k in [1, 3, 5]:
            row[f"recall_{k}"] = (
                len(set(retrieved[:k]) & relevant) / len(relevant) if relevant else None
            )
        rows.append(row)
    positive = [r for r in rows if r["kind"] == "positive"]
    negative = [r for r in rows if r["kind"] == "no_match"]
    summary = {
        f"recall_at_{k}": statistics.mean(r[f"recall_{k}"] for r in positive) for k in [1, 3, 5]
    }
    summary.update(
        {
            "hit_rate_at_3": statistics.mean(r["hit_rate_3"] for r in positive),
            "mrr_at_5": statistics.mean(r["reciprocal_rank"] for r in positive),
            "filter_correctness": statistics.mean(r["filter_correct"] for r in rows),
            "no_match_accuracy": statistics.mean(r["no_match_correct"] for r in negative),
            "positive_match_rate": statistics.mean(r["no_match_correct"] for r in positive),
            "latency_mean_ms": statistics.mean(r["latency_ms"] for r in rows),
            "latency_p95_ms": sorted(r["latency_ms"] for r in rows)[int(0.95 * (len(rows) - 1))],
        }
    )
    return rows, summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["hash", "sentence-transformers"], default="hash")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/hash")
    args = parser.parse_args()
    cases = json.loads((ROOT / "evaluation/questions.json").read_text())
    with tempfile.TemporaryDirectory() as folder:
        s = Settings(
            _env_file=None,
            database_provider="sqlite",
            llm_provider="deterministic",
            embedding_provider=args.provider,
            sqlite_path=Path(folder) / "incidents.db",
            embedding_cache=Path(folder) / "embeddings.db",
        )
        service = Service(s)
        seed(service)
        rows, summary = evaluate(service.engine, cases)
        identity = service.embedder.identity
    args.output.mkdir(parents=True, exist_ok=True)
    report = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "provider": identity,
        "database": "SQLite exact cosine",
        "threshold": s.similarity_threshold,
        "dataset_sha256": hashlib.sha256(
            (ROOT / "data/synthetic/incidents.jsonl").read_bytes()
        ).hexdigest(),
        "questions_sha256": hashlib.sha256(
            (ROOT / "evaluation/questions.json").read_bytes()
        ).hexdigest(),
        "question_count": len(cases),
        "summary": summary,
        "rows": rows,
    }
    (args.output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    with (args.output / "results.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# Measured retrieval regression",
        "",
        f"Provider: `{identity}`. 500 SYNTHETIC records; 40 positive questions and 10 out-of-domain negatives.",
        "",
        "| Metric | Measured value |",
        "|---|---:|",
    ]
    lines += [f"| {key} | {value:.4f} |" for key, value in summary.items()]
    lines += [
        "",
        "Recall divides retrieved relevant IDs by ALL labeled relevant IDs; Hit Rate does not. MRR is truncated at five.",
        "Filtered variants share scenario templates. This is not an independent industrial benchmark or a subjective answer-quality evaluation.",
        "No-match negatives are out of domain; hard in-domain abstention remains unvalidated. Empty-result filter checks are vacuously true; inspect positive_match_rate.",
        "Corpus embeddings are precomputed; latency includes query embedding and cache writes. Timings vary by host. No live Astra or production-performance claim.",
        "",
        "![Measured metrics](benchmark.svg)",
    ]
    (args.output / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    metrics = {
        k: summary[k]
        for k in [
            "recall_at_1",
            "recall_at_3",
            "recall_at_5",
            "hit_rate_at_3",
            "mrr_at_5",
            "no_match_accuracy",
        ]
    }
    with plt.style.context("dark_background"):
        fig, ax = plt.subplots(figsize=(10, 4.5), layout="constrained")
        fig.patch.set_facecolor("#09121f")
        ax.set_facecolor("#09121f")
        bars = ax.barh(list(metrics), list(metrics.values()), color="#34d3bd")
        ax.bar_label(bars, fmt="%.3f", padding=6)
        ax.set_xlim(0, 1.15)
        ax.set_title(
            f"Measured retrieval regression · {args.provider} · SYNTHETIC", loc="left", pad=20
        )
        fig.savefig(args.output / "benchmark.svg")
        plt.close(fig)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
