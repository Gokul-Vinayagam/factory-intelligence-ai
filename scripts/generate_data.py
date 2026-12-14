"""Deterministic SYNTHETIC fixtures; no model calls or network requests."""

import argparse
import json
import random
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from backend.schemas.models import Incident
from core.config import ROOT

# machine, symptom, root cause, component, historical action, downtime scale
SCENARIOS = [
    (
        "CNC",
        "Spindle vibration increases at high speed",
        "Spindle bearing wear",
        "spindle bearing",
        "Qualified personnel replaced the worn spindle bearing and verified vibration against OEM limits.",
        6,
    ),
    (
        "CNC",
        "Tool changer stalls between pockets",
        "Tool carousel proximity sensor misalignment",
        "proximity sensor",
        "Technician realigned the tool carousel sensor using the OEM setup procedure.",
        2,
    ),
    (
        "CNC",
        "Axis following error during rapid traverse",
        "Ballscrew lubrication restriction",
        "ballscrew",
        "Maintenance cleared the lubrication restriction and verified axis travel per OEM procedure.",
        3,
    ),
    (
        "CNC",
        "Coolant flow drops and tool temperature rises",
        "Clogged coolant filter",
        "coolant filter",
        "Maintenance replaced the clogged coolant filter and checked specified coolant flow.",
        1.5,
    ),
    (
        "CNC",
        "Workpiece dimensions drift after warmup",
        "Thermal compensation configuration error",
        "temperature sensor",
        "Engineering corrected the approved thermal compensation configuration and requalified the process.",
        4,
    ),
    (
        "Conveyor",
        "Belt drifts toward frame edge",
        "Conveyor roller alignment error",
        "idler roller",
        "Maintenance realigned the idler roller under the site isolation procedure.",
        2,
    ),
    (
        "Conveyor",
        "Drive motor trips under normal load",
        "Seized conveyor roller bearing",
        "roller bearing",
        "Qualified personnel replaced the seized roller bearing and verified drive load.",
        4,
    ),
    (
        "Conveyor",
        "Products accumulate before transfer point",
        "Blocked photoelectric sensor lens",
        "photoelectric sensor",
        "Maintenance cleaned the photoelectric lens and verified detection with approved test pieces.",
        1,
    ),
    (
        "Conveyor",
        "Belt slips during acceleration",
        "Insufficient conveyor belt tension",
        "belt tensioner",
        "Maintenance adjusted belt tension to the manufacturer specification.",
        2.5,
    ),
    (
        "Conveyor",
        "Intermittent speed feedback loss",
        "Damaged encoder cable",
        "encoder cable",
        "Electrical maintenance replaced the damaged encoder cable and checked feedback stability.",
        3,
    ),
    (
        "Press",
        "Ram descends slowly with pressure fluctuation",
        "Hydraulic seal leakage",
        "hydraulic seal",
        "Qualified hydraulic personnel replaced the leaking seal and validated pressure under OEM procedures.",
        7,
    ),
    (
        "Press",
        "Press cycle stops with guard interlock alarm",
        "Guard interlock switch misalignment",
        "guard interlock",
        "Authorized personnel restored guard alignment and validated all safety functions; no interlock was bypassed.",
        2,
    ),
    (
        "Press",
        "Formed parts show inconsistent depth",
        "Worn press tooling insert",
        "tooling insert",
        "Tooling staff replaced the worn insert and completed first-part inspection.",
        5,
    ),
    (
        "Press",
        "Hydraulic oil temperature climbs during cycles",
        "Restricted oil cooler airflow",
        "oil cooler",
        "Maintenance cleared the cooler airflow restriction and checked oil temperature limits.",
        3,
    ),
    (
        "Press",
        "Clutch engagement is delayed",
        "Pneumatic clutch regulator fault",
        "clutch regulator",
        "Qualified personnel replaced the faulty clutch regulator and verified safe cycling.",
        4,
    ),
    (
        "Compressor",
        "Discharge pressure cannot reach setpoint",
        "Air intake filter restriction",
        "intake filter",
        "Maintenance replaced the restricted intake filter and verified discharge pressure.",
        2,
    ),
    (
        "Compressor",
        "Compressor shuts down on high discharge temperature",
        "Low compressor lubricant level",
        "lubrication circuit",
        "Maintenance investigated lubricant loss and restored the specified lubricant level.",
        3,
    ),
    (
        "Compressor",
        "Frequent loaded unloaded cycling",
        "Receiver line air leak",
        "receiver line",
        "Qualified personnel repaired the identified receiver line leak after depressurization.",
        2.5,
    ),
    (
        "Compressor",
        "Oil carryover increases in outlet air",
        "Saturated separator element",
        "separator element",
        "Maintenance replaced the saturated separator element and checked carryover against specifications.",
        4,
    ),
    (
        "Compressor",
        "Motor struggles to restart after stop",
        "Unloader valve sticking",
        "unloader valve",
        "Qualified personnel serviced the sticking unloader valve and verified unloaded restart.",
        3.5,
    ),
]


def generate(count=500, seed=42):
    rng = random.Random(seed)
    rows = []
    for idx in range(count):
        scenario = idx % 20
        machine, symptom, cause, component, action, base = SCENARIOS[scenario]
        occurrence = idx // 20
        shift = rng.choice(["morning", "afternoon", "night"])
        severity = rng.choices(["low", "medium", "high", "critical"], weights=[15, 45, 30, 10])[0]
        downtime = round(max(0.25, rng.lognormvariate(0, 0.32) * base), 2)
        rows.append(
            Incident(
                incident_id=f"SYN-{idx + 1:04d}",
                machine=machine,
                machine_model=f"DEMO-{machine.upper()}-{1 + occurrence % 3}00",
                symptom=f"{symptom}; observed on {shift} shift under {rng.choice(['normal', 'peak', 'reduced'])} load.",
                root_cause=cause,
                fix_steps=[
                    "Qualified personnel isolated the equipment according to site and manufacturer procedures.",
                    action,
                    "The maintenance team documented inspection and authorized return to service.",
                ],
                downtime_hours=downtime,
                severity=severity,
                date=date(2024, 1, 1) + timedelta(days=occurrence * 18 + scenario),
                components=[component],
                keywords=[*component.split(), *cause.lower().split()[:3]],
                synthetic_data=True,
                created_at=datetime(2025, 6, 1, tzinfo=timezone.utc),
            )
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    target = ROOT / "data/synthetic/incidents.jsonl"
    if target.exists() and not args.force:
        print("Reusing existing dataset; --force is required to regenerate")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = generate(seed=args.seed)
    target.write_text("\n".join(r.model_dump_json() for r in rows) + "\n")
    stats = {
        "synthetic_data": True,
        "seed": args.seed,
        "count": len(rows),
        "machine_counts": dict(Counter(r.machine for r in rows)),
        "severity_counts": dict(Counter(r.severity for r in rows)),
        "root_cause_templates": 20,
        "average_downtime_hours": round(sum(r.downtime_hours for r in rows) / len(rows), 3),
    }
    (target.parent / "statistics.json").write_text(json.dumps(stats, indent=2))
    (target.parent / "sample.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in rows[:4]], indent=2)
    )
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
