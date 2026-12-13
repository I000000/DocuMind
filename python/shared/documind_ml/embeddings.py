"""Эмбеддинги для E5-family моделей.

Отличия от копии в AI Worker:
- Параметры (model_name, device, batch_size) передаются явно — нет зависимости
  от pydantic-settings конкретного сервиса.
- Кэш моделей по ключу (model_name, device): если сервис использует одну
  модель — один экземпляр; если экспериментирует с несколькими — по экземпляру
  на каждую.
- Префиксы 'passage: ' / 'query: ' зашиты, потому что E5 без них работает хуже.
"""

import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer as _ST

import structlog

logger = structlog.get_logger(__name__)

_models: dict[tuple[str, str], "_ST"] = {}
_lock = threading.Lock()


def _resolve_device(device: str) -> str:
    if device != "cuda":
        return device
    import torch  # noqa: PLC0415
    if not torch.cuda.is_available():
        logger.warning("cuda_unavailable_falling_back_to_cpu")
        return "cpu"
    return "cuda"


def get_model(model_name: str, device: str) -> "_ST":
    """Возвращает (или загружает) SentenceTransformer для пары (model_name, device)."""
    key = (model_name, device)
    cached = _models.get(key)
    if cached is not None:
        return cached

    with _lock:
        cached = _models.get(key)
        if cached is not None:
            return cached

        # Ленивый импорт — чтобы импорт documind_ml не тянул torch.
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415

        actual_device = _resolve_device(device)
        logger.info("loading_embedding_model", model=model_name, device=actual_device)
        model = SentenceTransformer(model_name, device=actual_device)
        model.eval()
        _models[key] = model
        logger.info("embedding_model_loaded", model=model_name, device=actual_device)
        return model


def embed_passages(
    texts: list[str],
    *,
    model_name: str,
    device: str,
    batch_size: int = 32,
) -> list[list[float]]:
    """Считает эмбеддинги для чанков документа. E5 требует префикс 'passage: '."""
    if not texts:
        return []

    import torch  # noqa: PLC0415

    model = get_model(model_name, device)
    prefixed = [f"passage: {t}" for t in texts]

    with torch.inference_mode():
        vectors = model.encode(
            prefixed,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
    return vectors.tolist()


def embed_query(
    text: str,
    *,
    model_name: str,
    device: str,
) -> list[float]:
    """Эмбеддинг поискового запроса. E5 требует префикс 'query: '."""
    import torch  # noqa: PLC0415

    model = get_model(model_name, device)
    with torch.inference_mode():
        vector = model.encode(
            [f"query: {text}"],
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
    return vector[0].tolist()


def get_embedding_dim(*, model_name: str, device: str) -> int:
    return get_model(model_name, device).get_sentence_embedding_dimension()