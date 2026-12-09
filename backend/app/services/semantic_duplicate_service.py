"""Optional, local-only multilingual semantic similarity for issue matching.

The model is deliberately not downloaded at request time. Install the optional
AI dependencies and place the model snapshot on disk before enabling it.
"""

import logging
from pathlib import Path
from threading import RLock
from typing import List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


class SemanticDuplicateService:
    _model = None
    _load_attempted = False
    _load_error: Optional[str] = None
    _lock = RLock()

    @classmethod
    def model_status(cls) -> dict:
        """Report a loaded local encoder, without downloading model files."""
        model_name = "intfloat/multilingual-e5-small"
        if not settings.semantic_duplicate_enabled:
            return {
                "available": False,
                "model": model_name,
                "model_version": None,
                "status": "disabled",
                "error": "Semantic duplicate matching is disabled.",
            }
        available = cls._load_model() is not None
        return {
            "available": available,
            "model": model_name,
            "model_version": None,
            "status": "available" if available else "unavailable",
            "error": cls._load_error,
        }

    @classmethod
    def _model_directory(cls) -> Optional[Path]:
        configured = settings.semantic_duplicate_model_path.strip()
        if configured:
            path = Path(configured).expanduser()
            candidates = [path] if path.is_absolute() else [path, Path(__file__).resolve().parents[3] / path]
            return next((candidate.resolve() for candidate in candidates if candidate.is_dir()), None)

        candidates = [
            Path("ai/models/multilingual-e5-small"),
            Path(__file__).resolve().parents[3] / "ai/models/multilingual-e5-small",
        ]
        if settings.ai_model_path:
            candidates.insert(
                0,
                Path(settings.ai_model_path).expanduser() / "multilingual-e5-small",
            )
        return next((path.resolve() for path in candidates if path.is_dir()), None)

    @classmethod
    def _load_model(cls):
        if not settings.semantic_duplicate_enabled:
            return None
        with cls._lock:
            if cls._load_attempted:
                return cls._model
            cls._load_attempted = True
            model_dir = cls._model_directory()
            if model_dir is None:
                cls._load_error = "Local multilingual embedding model directory not found."
                return None
            try:
                from sentence_transformers import SentenceTransformer

                cls._model = SentenceTransformer(
                    str(model_dir),
                    device="cpu",
                    local_files_only=True,
                )
            except Exception as exc:
                cls._load_error = f"Could not load local embedding model: {exc}"
                logger.warning(cls._load_error)
                cls._model = None
            return cls._model

    @classmethod
    def similarities(cls, query: str, passages: List[str]) -> Optional[List[float]]:
        """Return cosine similarities, or None when the optional model is unavailable.

        E5's task prefixes distinguish the submitted complaint (query) from
        stored issue descriptions (passages). Embeddings are normalized, so a
        dot product is cosine similarity.
        """
        if not isinstance(query, str) or not query.strip():
            return None
        if not passages:
            return []
        model = cls._load_model()
        if model is None:
            return None
        try:
            texts = [f"query: {query.strip()}"] + [
                f"passage: {passage.strip()}" for passage in passages
            ]
            vectors = model.encode(
                texts,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
                batch_size=32,
            )
            query_vector = vectors[0]
            return [float(query_vector @ vector) for vector in vectors[1:]]
        except Exception as exc:
            logger.warning("Semantic duplicate inference unavailable: %s", exc)
            return None

    @classmethod
    def reset_for_tests(cls) -> None:
        """Clear the lazy model state; intended for isolated tests only."""
        with cls._lock:
            cls._model = None
            cls._load_attempted = False
            cls._load_error = None
