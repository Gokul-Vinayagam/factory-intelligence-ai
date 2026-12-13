from astrapy import DataAPIClient
from astrapy.constants import VectorMetric
from astrapy.exceptions import DataAPIResponseException
from astrapy.info import CollectionDefinition

from backend.schemas.models import Incident
from database.repositories import DuplicateIncident
from embeddings.providers import cosine


def collection_definition(dimension):
    return (
        CollectionDefinition.builder()
        .with_vector_dimension(dimension)
        .with_vector_metric(VectorMetric.COSINE)
        .with_indexing(
            "allow",
            [
                "incident_id",
                "machine",
                "severity",
                "date",
                "downtime_hours",
                "embedding_model",
                "synthetic_data",
                "fingerprint",
            ],
        )
        .build()
    )


class AstraRepository:
    def __init__(self, settings, identity, collection=None):
        self.identity = identity
        if collection is not None:
            self.collection = collection
            return
        self.client = DataAPIClient()
        db = self.client.get_database(
            settings.astra_db_api_endpoint,
            token=settings.astra_db_application_token.get_secret_value(),
            keyspace=settings.astra_db_keyspace,
        )
        self.collection = db.get_collection(settings.astra_db_collection)
        options = self.collection.options()
        if (
            not options.vector
            or options.vector.dimension != settings.embedding_dimension
            or options.vector.metric != VectorMetric.COSINE
        ):
            raise ValueError("Astra collection must match embedding dimension and cosine metric")
        sample = self.collection.find_one({})
        if sample and sample.get("embedding_model") != identity:
            raise ValueError("Embedding model mismatch; use a new collection")

    @staticmethod
    def decode(document):
        row = {k: v for k, v in document.items() if k in Incident.model_fields}
        row["embedding"] = list(document.get("$vector", []))
        return Incident.model_validate(row)

    def insert(self, i):
        if i.embedding_model != self.identity:
            raise ValueError("Embedding identity mismatch")
        if self.collection.find_one({"fingerprint": i.fingerprint()}):
            raise DuplicateIncident("Exact incident content already exists")
        doc = i.model_dump(mode="json", exclude={"embedding"})
        doc.update({"_id": i.incident_id, "fingerprint": i.fingerprint(), "$vector": i.embedding})
        try:
            self.collection.insert_one(doc)
        except DataAPIResponseException as exc:
            if any(d.error_code == "DOCUMENT_ALREADY_EXISTS" for d in exc.error_descriptors):
                raise DuplicateIncident("Incident ID already exists") from exc
            raise

    def get(self, incident_id):
        doc = self.collection.find_one(
            {"_id": incident_id}, projection={"*": True, "$vector": True}
        )
        return self.decode(doc) if doc else None

    def list(self, filters, limit=1000, offset=0):
        docs = self.collection.find(
            filters.astra(), projection={"*": True, "$vector": True}, limit=offset + limit
        )
        return [self.decode(d) for idx, d in enumerate(docs) if idx >= offset]

    def search(self, vector, filters, limit):
        docs = self.collection.find(
            {**filters.astra(), "embedding_model": self.identity},
            sort={"$vector": vector},
            projection={"*": True, "$vector": True},
            limit=limit,
            include_similarity=True,
        )
        incidents = [self.decode(d) for d in docs]
        return [(i, cosine(vector, i.embedding)) for i in incidents]

    def health(self):
        count = len(list(self.collection.find({}, projection={"_id": True}, limit=1001)))
        return {
            "provider": "astra",
            "connected": True,
            "count": min(1000, count),
            "count_exact": count < 1001,
        }
