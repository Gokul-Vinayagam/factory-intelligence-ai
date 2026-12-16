"""Bounded CSV/JSON parser shared by the dashboard and command line."""

import csv
import io
import json

from backend.schemas.models import ImportRequest

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 250
LIST_FIELDS = ("fix_steps", "components", "keywords")


def parse_import(content, suffix):
    if len(content) > MAX_BYTES:
        raise ValueError("Import files must be 2 MiB or smaller")
    text = content.decode("utf-8-sig")
    if suffix.lower() == ".json":
        try:
            rows = json.loads(text)
        except RecursionError as exc:
            raise ValueError("JSON nesting is too deep") from exc
        if not isinstance(rows, list):
            raise ValueError("JSON must contain an array of incident records")
    elif suffix.lower() == ".csv":
        try:
            reader = csv.DictReader(io.StringIO(text), strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("CSV requires unique column names")
            rows = []
            for row in reader:
                if len(rows) >= MAX_ROWS:
                    raise ValueError("Import at most 250 records at a time")
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("CSV rows must match the header columns")
                for name in LIST_FIELDS:
                    if name in row:
                        row[name] = [part.strip() for part in row[name].split("|") if part.strip()]
                if row.get("synthetic_data", "").lower().strip() not in {"true", "false"}:
                    raise ValueError("Each CSV row must declare synthetic_data as true or false")
                row["synthetic_data"] = row["synthetic_data"].strip().lower() == "true"
                rows.append(row)
        except csv.Error as exc:
            raise ValueError("Invalid CSV structure or field size") from exc
    else:
        raise ValueError("Choose a UTF-8 .csv or .json file")
    return ImportRequest(incidents=rows)


def csv_template():
    stream = io.StringIO()
    fields = [
        "incident_id",
        "machine",
        "machine_model",
        "symptom",
        "root_cause",
        "fix_steps",
        "downtime_hours",
        "severity",
        "date",
        "components",
        "keywords",
        "synthetic_data",
    ]
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerow(
        {
            "incident_id": "IMPORT-EXAMPLE",
            "machine": "CNC",
            "machine_model": "DEMO-100",
            "symptom": "Example spindle vibration during operation",
            "root_cause": "Example documented bearing wear",
            "fix_steps": "Example documented inspection|Example documented verification",
            "downtime_hours": 2,
            "severity": "medium",
            "date": "2025-01-01",
            "components": "spindle bearing",
            "keywords": "spindle|vibration",
            "synthetic_data": "true",
        }
    )
    return stream.getvalue()
