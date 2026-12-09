"""Semantic question retrieval.

The deployment target is a free Render instance: no GPU, no model download
budget and no torch dependency.  The default semantic index is therefore LSA
(TF-IDF -> truncated SVD), a real dense vector representation that needs only
the scikit-learn dependency the project already ships.  Its model id is
recorded with every result.

If ``sentence-transformers`` is installed (``SMARTPYQ_SBERT_MODEL``), that
model is used instead and its identifier is reported.  The API never claims
Sentence Transformers are active when they are not.

Cosine similarity is a ranking score, never a probability.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional, Sequence

import numpy as np

_MODEL_CACHE: dict = {}


@dataclass
class SemanticIndexInfo:
    model_id: str
    embedding_dim: int
    backend: str


def _fingerprint(documents: Sequence[dict], text_key: str) -> str:
    payload = "\n".join(str(d.get(text_key, "")) for d in documents)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class SemanticIndex:
    """Cosine-ranked dense index with a recorded model id."""

    def __init__(self, documents: Sequence[dict], text_key: str = "text", id_key: str = "question_id"):
        self.documents = list(documents)
        self.text_key = text_key
        self.id_key = id_key
        self._backend = "none"
        self._model = None
        self._vectors = None
        self.model_id = "unavailable"
        self.embedding_dim = 0
        self._build()

    def _build(self) -> None:
        texts = [str(d.get(self.text_key, "")) for d in self.documents]
        if not texts:
            return
        # Optional: a real Sentence Transformers model, only if installed.
        model_name = os.environ.get("SMARTPYQ_SBERT_MODEL", "").strip()
        if model_name:
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore
                model = _MODEL_CACHE.get(model_name) or SentenceTransformer(model_name)
                _MODEL_CACHE[model_name] = model
                vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
                self._backend = "sentence-transformers"
                self._model = model
                self._vectors = np.asarray(vectors, dtype="float32")
                self.model_id = model_name
                self.embedding_dim = int(self._vectors.shape[1])
                return
            except Exception:
                # Fall through to LSA; the response reports the LSA model id.
                pass

        try:
            from sklearn.decomposition import TruncatedSVD
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.pipeline import make_pipeline
            from sklearn.preprocessing import Normalizer
        except ImportError:
            return

        n_docs = len(texts)
        n_features_estimate = 5000
        components = max(2, min(64, n_docs - 1, n_features_estimate - 1))
        pipeline = make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True),
            TruncatedSVD(n_components=components, random_state=42),
            Normalizer(copy=False),
        )
        try:
            vectors = pipeline.fit_transform(texts)
        except ValueError:
            return
        self._backend = "lsa"
        self._model = pipeline
        self._vectors = np.asarray(vectors, dtype="float32")
        self.model_id = f"lsa-tfidf-svd-{components}"
        self.embedding_dim = int(self._vectors.shape[1])

    @property
    def available(self) -> bool:
        return self._vectors is not None and self._model is not None

    def info(self) -> SemanticIndexInfo:
        return SemanticIndexInfo(self.model_id, self.embedding_dim, self._backend)

    def search(self, query: str, k: int = 10) -> List[dict]:
        if not self.available or not query.strip():
            return []
        try:
            if self._backend == "sentence-transformers":
                query_vec = self._model.encode(
                    [query], normalize_embeddings=True, show_progress_bar=False,
                )
                query_vec = np.asarray(query_vec, dtype="float32")
            else:
                query_vec = self._model.transform([query])
        except Exception:
            return []
        scores = np.asarray(self._vectors @ np.asarray(query_vec).reshape(-1)).reshape(-1)
        order = np.argsort(-scores)[:k]
        results = []
        for index in order:
            score = float(scores[index])
            if score <= 0:
                continue
            doc = self.documents[int(index)]
            results.append({
                "question_id": str(doc.get(self.id_key)),
                "text": doc.get(self.text_key, ""),
                "score": round(score, 4),
                "meta": {key: value for key, value in doc.items()
                         if key not in (self.text_key, self.id_key)},
            })
        return results


def semantic_search(documents: Sequence[dict], query: str, k: int = 10) -> dict:
    index = SemanticIndex(documents)
    return {
        "model": index.info().__dict__,
        "available": index.available,
        "results": index.search(query, k),
    }
