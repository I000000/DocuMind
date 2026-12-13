"""AI Worker-обёртка над documind_ml.embeddings.

Читает настройки из settings и передаёт в shared-пакет.
Вся логика (кэш моделей, lazy imports, префиксы) — в documind_ml.
"""

from documind_ml import embeddings as _ml

from documind_worker.config import settings


def embed_passages(texts: list[str]) -> list[list[float]]:
    return _ml.embed_passages(
        texts,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
        batch_size=settings.embedding_batch_size,
    )


def embed_query(text: str) -> list[float]:
    return _ml.embed_query(
        text,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )


def get_embedding_dim() -> int:
    return _ml.get_embedding_dim(
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )