"""AI Worker-обёртка над documind_ml.reranker."""

from documind_ml import reranker as _ml

from documind_worker.config import settings


def rerank(
    query: str,
    passages: list[str],
    top_k: int = 5,
) -> list[tuple[int, float]]:
    return _ml.rerank(
        query,
        passages,
        model_name=settings.reranker_model,
        device=settings.embedding_device,
        top_k=top_k,
    )