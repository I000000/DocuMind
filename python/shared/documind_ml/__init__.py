"""Общие ML-компоненты DocuMind: embedder, reranker, retrieval.

Используется двумя сервисами:
- documind_worker (AI Worker): обработка документов + warm-up
- search_service: retrieval и RAG

Модели должны быть ИДЕНТИЧНЫ в обоих сервисах — иначе эмбеддинги
в БД и эмбеддинги запроса несравнимы, поиск молча деградирует.
"""

from documind_ml import embeddings, reranker, retrieval

__all__ = ["embeddings", "reranker", "retrieval"]
__version__ = "0.1.0"