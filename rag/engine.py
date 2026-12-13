import logging
import re
from time import perf_counter

import httpx

from backend.schemas.models import Answer, CitedFact, Hit
from rag.llm import DeterministicSelector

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
        vector = self.embedder.encode([request.query])[0]
        candidates = self.repository.search(vector, request.filters, max(30, request.top_k * 4))
        query = tokens(request.query)
        hits = []
        for incident, similarity in candidates:
            lexical = len(query & tokens(incident.search_text())) / max(1, len(query))
            if similarity < self.threshold or (self.embedder.provider == "hash" and lexical < 0.15):
                continue
            if request.filters.matches(incident):
                hits.append(
                    Hit(
                        incident=incident,
                        similarity=round(similarity, 6),
                        score=round(0.85 * similarity + 0.15 * lexical, 6),
                    )
                )
        return sorted(hits, key=lambda h: (-h.score, h.incident.incident_id))[: request.top_k]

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
        coherent = (
            len(hits) >= 3 and len({(h.incident.machine, h.incident.root_cause) for h in hits}) == 1
        )
        values = [h.incident.downtime_hours for h in hits]
        synthetic = any(h.incident.synthetic_data for h in hits)
        uncertainty = "Similarity is not a diagnosis probability. Retrieved scenarios may not explain this fault. Downtime is an observed sample range, not a calibrated prediction. No validated failure-forecasting model is included."
        if synthetic:
            uncertainty += (
                " Evidence includes SYNTHETIC scenarios; estimates are demonstration-only."
            )
        if not coherent:
            uncertainty += " No downtime estimate: fewer than three coherent records."
        return Answer(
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
