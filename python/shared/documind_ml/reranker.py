"""Cross-encoder reranker для пар (query, passage).

Отличия от копии в AI Worker:
- model_name и device передаются явно (не из settings конкретного сервиса).
- Кэш моделей по ключу (model_name, device).
"""

import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder as _CE

import structlog

logger = structlog.get_logger(__name__)

_models: dict[tuple[str, str], "_CE"] = {}
_lock = threading.Lock()


def _resolve_device(device: str) -> str:
    if device != "cuda":
        return device
    import torch  # noqa: PLC0415
    if not torch.cuda.is_available():
        logger.warning("cuda_unavailable_falling_back_to_cpu")
        return "cpu"
    return "cuda"


def get_model(model_name: str, device: str) -> "_CE":
    key = (model_name, device)
    cached = _models.get(key)
    if cached is not None:
        return cached

    with _lock:
        cached = _models.get(key)
        if cached is not None:
            return cached

        from sentence_transformers import CrossEncoder  # noqa: PLC0415

        actual_device = _resolve_device(device)
        logger.info("loading_reranker_model", model=model_name, device=actual_device)
        model = CrossEncoder(model_name, device=actual_device, max_length=512)
        _models[key] = model
        logger.info("reranker_model_loaded", model=model_name, device=actual_device)
        return model


def rerank(
    query: str,
    passages: list[str],
    *,
    model_name: str,
    device: str,
    top_k: int = 5,
) -> list[tuple[int, float]]:
    """Пересчитывает релевантность пар (query, passage).

    Возвращает [(original_index, score)], отсортированный по убыванию.
    """
    if not passages:
        return []

    import torch  # noqa: PLC0415

    model = get_model(model_name, device)
    pairs = [(query, p) for p in passages]

    with torch.inference_mode():
        scores = model.predict(
            pairs,
            batch_size=8,
            show_progress_bar=False,
            convert_to_numpy=True,
        )

    indexed = list(enumerate(scores.tolist()))
    indexed.sort(key=lambda x: x[1], reverse=True)
    return indexed[:top_k]