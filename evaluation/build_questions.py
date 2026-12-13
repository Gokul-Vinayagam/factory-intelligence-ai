import json

from core.config import ROOT
from scripts.generate_data import SCENARIOS
from scripts.validate_data import load_dataset

QUERIES = [
    "CNC spindle vibrates at high speed; bearing noise is increasing",
    "CNC tool changer stalls with a misaligned proximity sensor",
    "CNC axis following error and restricted ballscrew lubrication",
    "CNC coolant flow is low and the filter appears clogged",
    "CNC dimensions drift after warmup with a thermal compensation error",
    "Conveyor belt drifts sideways near a misaligned idler roller",
    "Conveyor drive trips and a roller bearing has seized",
    "Conveyor products accumulate at a dirty photoelectric sensor",
    "Conveyor belt slips on acceleration with low belt tension",
    "Conveyor loses speed feedback through a damaged encoder cable",
    "Press ram is slow and hydraulic pressure fluctuates from seal leakage",
    "Press cycle stops with a misaligned guard interlock switch",
    "Press forming depth varies and tooling insert is worn",
    "Press hydraulic oil overheats with restricted cooler airflow",
    "Press clutch engagement delay with a pneumatic regulator fault",
    "Compressor cannot reach discharge pressure with a restricted intake filter",
    "Compressor high discharge temperature shutdown and low lubricant level",
    "Compressor cycles loaded unloaded frequently with a receiver line leak",
    "Compressor outlet air contains oil from a saturated separator",
    "Compressor motor cannot restart because the unloader valve sticks",
]
NEGATIVES = [
    "What is the weather in Tokyo tomorrow?",
    "Explain the history of medieval poetry",
    "How do I bake a chocolate cake?",
    "Recommend a science fiction novel",
    "What is the capital of Argentina?",
    "How do dolphins communicate underwater?",
    "Summarize the rules of chess",
    "Describe the orbit of Neptune",
    "How do I renew a passport?",
    "Translate hello into Japanese",
]


def questions():
    records = load_dataset()
    result = []
    for index, scenario in enumerate(SCENARIOS):
        machine, _, cause, *_ = scenario
        for variant in range(2):
            filters = {"machine": machine, **({"severity": "high"} if variant else {})}
            result.append(
                {
                    "id": f"Q-{len(result) + 1:03}",
                    "query": QUERIES[index]
                    if not variant
                    else "Investigate this reported fault: " + QUERIES[index].lower(),
                    "expected_incident_ids": [
                        r.incident_id
                        for r in records
                        if r.root_cause == cause and (not variant or r.severity == "high")
                    ],
                    "expected_machine": machine,
                    "relevant_root_cause": cause,
                    "filters": filters,
                    "metadata": {
                        "kind": "positive",
                        "synthetic": True,
                        "scenario_index": index,
                        "split": "template-regression",
                    },
                }
            )
    for query in NEGATIVES:
        result.append(
            {
                "id": f"Q-{len(result) + 1:03}",
                "query": query,
                "expected_incident_ids": [],
                "expected_machine": None,
                "relevant_root_cause": None,
                "filters": {},
                "metadata": {"kind": "no_match", "synthetic": True, "split": "template-regression"},
            }
        )
    return result


if __name__ == "__main__":
    (ROOT / "evaluation/questions.json").write_text(json.dumps(questions(), indent=2) + "\n")
    print("Wrote 50 deterministic evaluation questions")
