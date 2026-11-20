"""Text embeddings and re-ranking, both running locally (no API key).

- Embedder: turns text into a 384-number vector; similar meaning → nearby vectors.
- Reranker: a cross-encoder that reads (question, chunk) together and scores how well
  the chunk answers the question. Slower but much more precise than vector distance,
  so it only re-orders the ~20 best candidates.

Models run with fastembed (ONNX Runtime) instead of PyTorch: same models, about
1.5 GB smaller image and far less RAM. Model files are downloaded once and cached.
The "fake" provider is deterministic and offline, for tests.
"""

import hashlib
import math
import re
import threading
from collections.abc import Sequence
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings
from app.core.constants import EMBEDDING_DIM

_WORD = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class Reranker(Protocol):
    def score(self, query: str, documents: Sequence[str]) -> list[float]: ...


class LocalEmbedder:
    def __init__(
        self,
        model_name: str,
        cache_dir: str | None,
        threads: int | None = None,
        batch_size: int = 16,
    ) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir, threads=threads)
        self._batch_size = batch_size
        self._lock = threading.Lock()  # ONNX sessions are shared; keep calls serialized

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        with self._lock:
            return [
                vector.tolist()
                for vector in self._model.embed(list(texts), batch_size=self._batch_size)
            ]

    def embed_query(self, text: str) -> list[float]:
        with self._lock:
            return [float(x) for x in next(iter(self._model.query_embed(text)))]


class LocalReranker:
    def __init__(self, model_name: str, cache_dir: str | None, threads: int | None = None) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self._model = TextCrossEncoder(model_name=model_name, cache_dir=cache_dir, threads=threads)
        self._lock = threading.Lock()

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        if not documents:
            return []
        with self._lock:
            return [float(s) for s in self._model.rerank(query, list(documents))]


def _tokens(text: str) -> list[str]:
    stop = {"the", "a", "an", "of", "and", "or", "to", "in", "is", "are", "what", "how", "does"}
    return [w for w in _WORD.findall(text.lower()) if w not in stop]


class FakeEmbedder:
    """Bag-of-words hashed into a unit vector: texts sharing words get similar vectors."""

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in _tokens(text):
            digest = hashlib.md5(word.encode(), usedforsecurity=False).digest()
            vector[int.from_bytes(digest[:4], "big") % EMBEDDING_DIM] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


class FakeReranker:
    """Score = 3 x (question words found in the chunk) - 8."""

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        words = set(_tokens(query))
        # No shared words → -8 (below the default cutoff of -6): "not relevant".
        return [float(len(words & set(_tokens(doc)))) * 3 - 8 for doc in documents]


@lru_cache
def get_embedder() -> Embedder:
    s = get_settings()
    if s.embedding_provider == "fake":
        return FakeEmbedder()
    return LocalEmbedder(s.embedding_model, s.model_cache_dir, s.model_threads, s.embed_batch_size)


@lru_cache
def get_reranker() -> Reranker:
    s = get_settings()
    if s.embedding_provider == "fake":
        return FakeReranker()
    return LocalReranker(s.reranker_model, s.model_cache_dir, s.model_threads)
