from backend.schemas.models import Incident
from core.config import ROOT


def load_dataset():
    rows = [
        Incident.model_validate_json(line)
        for line in (ROOT / "data/synthetic/incidents.jsonl").read_text().splitlines()
        if line.strip()
    ]
    assert len(rows) == 500
    assert all(i.synthetic_data for i in rows)
    assert len({i.incident_id for i in rows}) == len(rows)
    assert len({i.fingerprint() for i in rows}) == len(rows)
    assert all(
        sum(i.machine == m for i in rows) == 125 for m in ["CNC", "Conveyor", "Press", "Compressor"]
    )
    return rows


if __name__ == "__main__":
    print({"validated": len(load_dataset()), "synthetic_data": True})
