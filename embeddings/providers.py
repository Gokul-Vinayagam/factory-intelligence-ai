import hashlib
import json
import os
import sqlite3
from contextlib import closing
from threading import Lock

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer


class Embedder:
    def __init__(self, settings):
        self.provider = settings.embedding_provider
        self.dimension = settings.embedding_dimension
        model = settings.embedding_model if self.provider != "hash" else "word12-v1"
        self.identity = f"{self.provider}:{model}:{self.dimension}"
        self.lock = Lock()
        self.path = settings.embedding_cache
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
        if self.provider == "hash":
            self.model = HashingVectorizer(
                n_features=self.dimension,
                alternate_sign=False,
                ngram_range=(1, 2),
                norm="l2",
                stop_words="english",
            )
        else:
            from embeddings.local_model import verify_model

            digest = verify_model(settings)
            # Runtime must never resolve a Hub model, download files, or send telemetry.
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
            os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
            from sentence_transformers import SentenceTransformer

            self.identity += ":" + settings.embedding_revision + ":" + digest
            self.model = SentenceTransformer(
                str(settings.embedding_model_path),
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
                token=False,
            )
            dimension = getattr(self.model, "get_embedding_dimension", None)
            actual = dimension() if dimension else self.model.get_sentence_embedding_dimension()
            if actual != self.dimension:
                raise ValueError("Embedding dimension does not match model")

    def encode(self, texts):
        if not texts:
            return []
        texts = [" ".join(t.lower().split()) for t in texts]
        keys = [hashlib.sha256((self.identity + "\0" + t).encode()).hexdigest() for t in texts]
        with self.lock, closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            cached = {
                k: json.loads(row[0])
                for k in set(keys)
                if (row := db.execute("SELECT value FROM vectors WHERE key=?", (k,)).fetchone())
            }
            missing = list(dict.fromkeys(k for k in keys if k not in cached))
            lookup = dict(zip(keys, texts, strict=True))
            if missing:
                batch = [lookup[k] for k in missing]
                vectors = (
                    self.model.transform(batch).toarray()
                    if self.provider == "hash"
                    else self.model.encode(
                        batch, normalize_embeddings=True, batch_size=32, show_progress_bar=False
                    )
                )
                for key, vector in zip(missing, vectors, strict=True):
                    value = np.asarray(vector, dtype=float).tolist()
                    if len(value) != self.dimension or not np.isfinite(value).all():
                        raise ValueError("Invalid embedding")
                    db.execute(
                        "INSERT OR IGNORE INTO vectors VALUES (?,?)", (key, json.dumps(value))
                    )
                    cached[key] = value
            return [cached[k] for k in keys]


def cosine(a, b):
    a, b = np.asarray(a), np.asarray(b)
    denominator = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.clip(np.dot(a, b) / denominator, -1, 1)) if denominator else 0.0
