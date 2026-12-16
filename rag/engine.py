import logging
import re
from time import perf_counter

import httpx

from backend.schemas.models import Answer, CitedFact, EvidenceGroup, Hit
from embeddings.providers import cosine
from rag.llm import DeterministicSelector
from rag.query import assist_query

NO_MATCH = "No close historical match found. The system cannot provide a reliable evidence-backed diagnosis."
SAFETY = "Historical fixes are not guaranteed safe repair procedures. Maintenance recommendations must be validated by qualified personnel and applicable machine safety procedures, including isolation and lockout/tagout where required."
STOP = {
    "the",
    "and",
    "with",
    "for",
    "what",
    "why",
    "does",
    "this",
    "that",
    "our",
    "has",
    "machine",
    "please",
    "help",
    "after",
    "during",
    "from",
    "can",
    "how",
    "when",
    "are",
}


def tokens(text):
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2 and t not in STOP}


class RAGEngine:
    def __init__(self, repository, embedder, threshold=0.32, selector=None):
        self.repository, self.embedder, self.threshold = repository, embedder, threshold
        self.selector = selector or DeterministicSelector()

    def retrieve(self, request):
        # IDs address records directly; never disguise a lookup as cosine similarity.
        incident = self.repository.get(request.query)
        if incident is None and re.fullmatch(r"(?:SYN|USR|INC)-[A-Z0-9_-]+", request.query, re.I):
            incident = self.repository.get(request.query.upper())
            if incident is None:
                return []
        if incident is not None:
            if not request.filters.matches(incident):
                return []
            vector = self.embedder.encode([request.query])[0]
            return [
                Hit(
                    incident=incident,
                    similarity=round(cosine(vector, incident.embedding), 6),
                    score=1.0,
                    match_method="incident_id",
                    retrieval_query=request.query,
                )
            ]

        queries = [request.query]
        assisted, adjustments = assist_query(request.query)
        if request.query_assistance and adjustments:
            queries.append(assisted)
        hits = {}
        for text, vector in zip(queries, self.embedder.encode(queries), strict=True):
            candidates = self.repository.search(vector, request.filters, max(30, request.top_k * 4))
            query = tokens(text)
            for incident, similarity in candidates:
                overlap = query & tokens(incident.search_text())
                lexical = len(overlap) / max(1, len(query))
                # Machine names alone cannot support an evidence-backed symptom match.
                meaningful = overlap - {"cnc", "conveyor", "press", "compressor"}
                if similarity < self.threshold or (
                    self.embedder.provider == "hash" and (lexical < 0.15 or not meaningful)
                ):
                    continue
                if not request.filters.matches(incident):
                    continue
                hit = Hit(
                    incident=incident,
                    similarity=round(similarity, 6),
                    score=round(0.85 * similarity + 0.15 * lexical, 6),
                    match_method="vector" if text == request.query else "assisted_query",
                    matched_terms=sorted(overlap),
                    retrieval_query=text,
                )
                previous = hits.get(incident.incident_id)
                if previous is None or hit.score > previous.score:
                    hits[incident.incident_id] = hit
        return sorted(hits.values(), key=lambda h: (-h.score, h.incident.incident_id))[
            : request.top_k
        ]

    def answer(self, request):
        started = perf_counter()
        hits = self.retrieve(request)
        provider = self.selector.name
        if hits:
            try:
                hits = self.selector.select(request.query, hits)
            except (ValueError, KeyError, TypeError, IndexError, OSError, httpx.HTTPError):
                logging.getLogger("factory").warning(
                    "llm_selection_failed_using_deterministic_evidence"
                )
                provider = "deterministic (LLM selection failed)"
        causes, fixes, observations = [], [], []
        for hit in hits:
            i = hit.incident
            causes.append(CitedFact(text=i.root_cause, incident_id=i.incident_id))
            fixes.extend(CitedFact(text=s, incident_id=i.incident_id) for s in i.fix_steps)
            observations.append(
                CitedFact(text=f"{i.downtime_hours:g} hours", incident_id=i.incident_id)
            )
        grouped = {}
        for hit in hits:
            i = hit.incident
            grouped.setdefault((i.machine, i.root_cause), []).append(i)
        groups = []
        for (machine, cause), records in grouped.items():
            downtime = [i.downtime_hours for i in records]
            groups.append(
                EvidenceGroup(
                    machine=machine,
                    root_cause=cause,
                    citations=[i.incident_id for i in records],
                    record_count=len(records),
                    observed_downtime_range=(min(downtime), max(downtime))
                    if len(records) >= 3
                    else None,
                    synthetic_data=any(i.synthetic_data for i in records),
                )
            )
        coherent = len(hits) >= 3 and len(groups) == 1
        status = (
            "none"
            if not hits
            else "mixed"
            if len(groups) > 1
            else "consistent"
            if coherent
            else "sparse"
        )
        values = [h.incident.downtime_hours for h in hits]
        synthetic = any(h.incident.synthetic_data for h in hits)
        uncertainty = "Similarity is not a diagnosis probability. Retrieved scenarios may not explain this fault. Downtime is an observed sample range, not a calibrated prediction. No validated failure-forecasting model is included."
        if synthetic:
            uncertainty += (
                " Evidence includes SYNTHETIC scenarios; estimates are demonstration-only."
            )
        if status == "mixed":
            uncertainty += " Retrieved records describe different causes; do not combine their repair steps or downtime ranges."
        if not coherent:
            uncertainty += " No downtime estimate: fewer than three coherent records."
        return Answer(
            evidence_groups=groups,
            evidence_status=status,
            query_adjustments=assist_query(request.query)[1]
            if request.query_assistance and not (hits and hits[0].match_method == "incident_id")
            else [],
            matched=bool(hits),
            interpretation="Retrieved scenarios suggest possible explanations; they do not establish a diagnosis."
            if hits
            else NO_MATCH,
            historical_incidents=hits,
            possible_root_causes=causes,
            historical_fix_steps=fixes,
            downtime_observations=observations,
            estimated_downtime_range=(min(values), max(values)) if coherent else None,
            confidence="moderate"
            if coherent and not synthetic
            else "limited"
            if hits
            else "insufficient",
            uncertainty=uncertainty,
            citations=[h.incident.incident_id for h in hits],
            safety_warning=SAFETY,
            answer_provider=provider,
            latency_ms=round((perf_counter() - started) * 1000, 2),
        )
