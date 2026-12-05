"""Local multilingual embedding service for RAG."""

import asyncio
import logging
import threading
from pathlib import Path
from typing import Any, List, Tuple

import torch
import torch.nn.functional as functional
from transformers import AutoModel, AutoTokenizer

from ..config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmbeddingService:
    """Generate normalized multilingual E5 vectors on the local CPU."""

    def __init__(self) -> None:
        model_path = Path(settings.embedding_model_path)
        if not model_path.is_absolute():
            model_path = Path(__file__).resolve().parents[2] / model_path
        self.model_path = model_path
        self._tokenizer: Any = None
        self._model: Any = None
        self._load_lock = threading.Lock()
        self._inference_lock = threading.Lock()

    def _load_model(self) -> Tuple[Any, Any]:
        with self._load_lock:
            if self._model is None:
                if not self.model_path.is_dir():
                    raise FileNotFoundError(
                        f"Embedding model directory not found: {self.model_path}. "
                        "Download intfloat/multilingual-e5-small before starting the app."
                    )
                self._tokenizer = AutoTokenizer.from_pretrained(
                    self.model_path,
                    local_files_only=True,
                )
                self._model = AutoModel.from_pretrained(
                    self.model_path,
                    local_files_only=True,
                )
                self._model.eval()
                logger.info("Loaded local embedding model from %s", self.model_path)
            return self._tokenizer, self._model

    def _encode(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        with self._inference_lock, torch.inference_mode():
            tokenizer, model = self._load_model()
            batch = tokenizer(
                texts,
                max_length=512,
                padding=True,
                truncation=True,
                return_tensors="pt",
            )
            output = model(**batch)
            mask = batch["attention_mask"].unsqueeze(-1).to(
                output.last_hidden_state.dtype
            )
            vectors = (output.last_hidden_state * mask).sum(dim=1)
            vectors = vectors / mask.sum(dim=1).clamp(min=1e-9)
            vectors = functional.normalize(vectors, p=2, dim=1)
            result = vectors.cpu().tolist()

        invalid_dimensions = [
            len(vector)
            for vector in result
            if len(vector) != settings.embedding_dimensions
        ]
        if invalid_dimensions:
            raise ValueError(
                "Embedding model returned an unexpected vector dimension; "
                f"expected {settings.embedding_dimensions}."
            )
        return result

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed document passages, adding E5's required passage prefix."""
        try:
            passages = [f"passage: {text}" for text in texts]
            embeddings = await asyncio.to_thread(self._encode, passages)
            logger.info("Generated local embeddings for %s texts", len(texts))
            return embeddings
        except Exception:
            logger.exception("Failed to generate local document embeddings")
            raise

    async def embed_query(self, query: str) -> List[float]:
        """Embed a search query using E5's required query prefix."""
        try:
            embeddings = await asyncio.to_thread(
                self._encode,
                [f"query: {query}"],
            )
            return embeddings[0]
        except Exception:
            logger.exception("Failed to generate local query embedding")
            raise


embedding_service = EmbeddingService()
