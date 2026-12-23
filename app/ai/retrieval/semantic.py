"""Semantic question retrieval.

The free production worker uses sparse TF-IDF retrieval to stay within the
512 MiB RAM budget, with explicit model metadata rather than claiming dense
embeddings. Local development/evaluation keeps the LSA (TF-IDF -> truncated
SVD) dense vector implementation and optional sentence-transformers.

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

from app.core.config import settings
from app.services.sparse_tfidf import SparseTfidfIndex, cosine as sparse_cosine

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
        # The free production worker must not import SciPy/BLAS or allocate
        # dense embeddings alongside document OCR. Report the actual sparse
        # retrieval backend; dense evaluation remains available offline.
        if settings.ENV == "production":
            self._model = SparseTfidfIndex(texts)
            self._vectors = self._model.vectors
            self._backend = "sparse-tfidf"
            self.model_id = "sparse-tfidf-unigram"
            return

        import numpy as np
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

    def pair_cosine(self, left: int, right: int) -> Optional[float]:
        """Only real dense embeddings are evidence for semantic classification."""
        if not self.available or self._backend == "sparse-tfidf":
            return None
        return float(self._vectors[left] @ self._vectors[right])

    def search(self, query: str, k: int = 10) -> List[dict]:
        if not self.available or not query.strip():
            return []
        if self._backend == "sparse-tfidf":
            query_vector = self._model.transform(query)
            scores = [sparse_cosine(row, query_vector) for row in self._vectors]
            order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:k]
            return [{"question_id": str(self.documents[i].get(self.id_key)),
                     "text": self.documents[i].get(self.text_key, ""),
                     "score": round(scores[i], 4),
                     "meta": {key: value for key, value in self.documents[i].items()
                              if key not in (self.text_key, self.id_key)}}
                    for i in order if scores[i] > 0]
        import numpy as np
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
