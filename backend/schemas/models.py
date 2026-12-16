import hashlib
import re
from datetime import date as Date
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

Machine = Literal["CNC", "Conveyor", "Press", "Compressor"]
Severity = Literal["low", "medium", "high", "critical"]
Text = Annotated[str, Field(min_length=2, max_length=2000)]
Short = Annotated[str, Field(min_length=1, max_length=120)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class IncidentInput(StrictModel):
    incident_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{2,63}$")
    machine: Machine
    machine_model: Short
    symptom: Text
    root_cause: Text
    fix_steps: list[Text] = Field(min_length=1, max_length=20)
    downtime_hours: float = Field(ge=0, le=8760)
    severity: Severity
    date: Date
    components: list[Short] = Field(min_length=1, max_length=20)
    keywords: list[Short] = Field(min_length=1, max_length=30)
    synthetic_data: bool = True

    @field_validator("date")
    @classmethod
    def not_future(cls, value):
        if value > datetime.now(timezone.utc).date():
            raise ValueError("Future incident date")
        return value

    def search_text(self):
        return " ".join(
            [self.machine, self.symptom, self.root_cause, *self.components, *self.keywords]
        )

    def fingerprint(self):
        text = "|".join(
            [self.machine, self.machine_model, str(self.date), self.symptom, self.root_cause]
        )
        return hashlib.sha256(re.sub(r"\s+", " ", text.lower()).encode()).hexdigest()


class Incident(IncidentInput):
    embedding: list[float] = Field(default_factory=list, max_length=4096)
    embedding_model: str = "unembedded"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Filters(StrictModel):
    machine: Machine | None = None
    severity: Severity | None = None
    min_downtime: float | None = Field(None, ge=0)
    max_downtime: float | None = Field(None, ge=0)
    date_from: Date | None = None
    date_to: Date | None = None

    @model_validator(mode="after")
    def ranges(self):
        if (
            self.min_downtime is not None
            and self.max_downtime is not None
            and self.min_downtime > self.max_downtime
        ):
            raise ValueError("Reversed downtime range")
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("Reversed date range")
        return self

    def matches(self, i):
        return all(
            [
                self.machine is None or i.machine == self.machine,
                self.severity is None or i.severity == self.severity,
                self.min_downtime is None or i.downtime_hours >= self.min_downtime,
                self.max_downtime is None or i.downtime_hours <= self.max_downtime,
                self.date_from is None or i.date >= self.date_from,
                self.date_to is None or i.date <= self.date_to,
            ]
        )

    def astra(self):
        result = {
            k: getattr(self, k) for k in ["machine", "severity"] if getattr(self, k) is not None
        }
        for name, lo, hi in [
            ("downtime_hours", self.min_downtime, self.max_downtime),
            ("date", self.date_from, self.date_to),
        ]:
            bounds = {}
            for op, value in [("$gte", lo), ("$lte", hi)]:
                if value is not None:
                    bounds[op] = value.isoformat() if isinstance(value, Date) else value
            if bounds:
                result[name] = bounds
        return result


class SearchRequest(StrictModel):
    query: str = Field(min_length=3, max_length=1000)
    filters: Filters = Field(default_factory=Filters)
    top_k: int = Field(5, ge=1, le=20)
    query_assistance: bool = True

    @field_validator("query")
    @classmethod
    def normalize(cls, text):
        text = " ".join(text.split())
        if len(text) < 3 or not any(c.isalnum() for c in text):
            raise ValueError("Enter a meaningful question")
        return text


class Hit(StrictModel):
    incident: Incident
    similarity: float
    score: float
    match_method: Literal["vector", "assisted_query", "incident_id"] = "vector"
    matched_terms: list[str] = Field(default_factory=list)
    retrieval_query: str = ""


class CitedFact(StrictModel):
    text: str
    incident_id: str


class EvidenceGroup(StrictModel):
    machine: str
    root_cause: str
    citations: list[str]
    record_count: int
    observed_downtime_range: tuple[float, float] | None
    synthetic_data: bool


class Answer(StrictModel):
    matched: bool
    interpretation: str
    historical_incidents: list[Hit]
    possible_root_causes: list[CitedFact]
    historical_fix_steps: list[CitedFact]
    downtime_observations: list[CitedFact]
    estimated_downtime_range: tuple[float, float] | None
    confidence: Literal["insufficient", "limited", "moderate"]
    uncertainty: str
    citations: list[str]
    safety_warning: str
    answer_provider: str
    latency_ms: float
    evidence_groups: list[EvidenceGroup] = Field(default_factory=list)
    evidence_status: Literal["none", "sparse", "consistent", "mixed"] = "none"
    query_adjustments: list[str] = Field(default_factory=list)


class ImportIncident(IncidentInput):
    # Imports must explicitly declare provenance; never guess that records are real.
    synthetic_data: StrictBool


class ImportRequest(StrictModel):
    incidents: list[ImportIncident] = Field(min_length=1, max_length=250)
    dry_run: bool = True
