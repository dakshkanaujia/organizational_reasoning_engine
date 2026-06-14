"""
Local embeddings (Execution PRD ADR-005).

We use sentence-transformers all-MiniLM-L6-v2: 384 dimensions, L2-normalised, cosine distance.
Local + deterministic means the demo has no embedding-API dependency and the same text always
produces the same vector -- which is what makes the V1 failures reproducible (NFR-07).

The model (~90 MB) downloads on first use and is cached by the library thereafter.
"""
from __future__ import annotations

import threading

from app.config import settings

_model = None
_lock = threading.Lock()


def _get_model():
    """Lazy-load the model once. Import is inside the function so importing this module is cheap."""
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(settings.embed_model)
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts into normalised 384-d vectors."""
    model = _get_model()
    vectors = model.encode(
        texts,
        normalize_embeddings=True,  # cosine distance assumes unit vectors
        convert_to_numpy=True,
    )
    return vectors.tolist()


def embed_one(text: str) -> list[float]:
    return embed([text])[0]


def is_loaded() -> bool:
    return _model is not None
