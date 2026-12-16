"""Двухступенчатый retrieval: pgvector + cross-encoder rerank.

Используется:
- AI Worker (`/test/search`) — для отладки
- Search Service (`SemanticSearch`) — production-путь
"""

import hashlib
from dataclasses import dataclass

import asyncpg

from documind_ml import embeddings, reranker


@dataclass(frozen=True)
class SearchHit:
    chunk_id: int
    document_id: str
    document_title: str
    chunk_index: int
    page: int          # 0 = неизвестна (DOCX/TXT)
    content: str
    vec_score: float   # cosine similarity из pgvector
    rerank_score: float  # cross-encoder score


async def semantic_search(
    conn: asyncpg.Connection,
    query: str,
    *,
    model_name: str,
    device: str,
    reranker_model_name: str,
    batch_size: int = 32,
    top_k: int = 5,
    retrieve_k: int = 20,
    document_ids: list[str] | None = None,
) -> list[SearchHit]:
    """Находит top_k чанков по запросу.

    Шаг 1: pgvector достаёт retrieve_k кандидатов по косинусу.
    Шаг 2: cross-encoder пересчитывает релевантность и оставляет top_k.
    """
    query_vector = embeddings.embed_query(
        query, model_name=model_name, device=device,
    )

    # Фильтр по документам — через ANY($2). Если пусто — без фильтра.
    if document_ids:
        where = "WHERE dc.document_id = ANY($2::uuid[])"
        params: list = [query_vector, document_ids]
    else:
        where = ""
        params = [query_vector]

    sql = f"""
        SELECT
            dc.id AS chunk_id,
            dc.document_id,
            d.title,
            dc.chunk_index,
            COALESCE(dc.page, 0) AS page,
            dc.content,
            1 - (dc.embedding <=> $1) AS vec_score
        FROM document_chunks dc
        JOIN documents d ON d.id = dc.document_id
        {where}
        ORDER BY dc.embedding <=> $1
        LIMIT {retrieve_k}
    """
    rows = await conn.fetch(sql, *params)

    if not rows:
        return []

    # Дедупликация по content: если пользователь загрузил один и тот же файл
    # дважды, retrieval вернёт одинаковые чанки из разных document_id.
    # Оставляем по одному на уникальный content — первый встретившийся,
    # т.к. rows отсортированы по убыванию vec_score (ORDER BY embedding <=> $1).
    seen: set[str] = set()
    unique_rows = []
    for row in rows:
        digest = hashlib.sha1(row["content"].strip().encode("utf-8")).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        unique_rows.append(row)
    rows = unique_rows

    passages = [row["content"] for row in rows]
    ranked = reranker.rerank(
        query,
        passages,
        model_name=reranker_model_name,
        device=device,
        top_k=top_k,
    )

    return [
        SearchHit(
            chunk_id=rows[idx]["chunk_id"],
            document_id=str(rows[idx]["document_id"]),
            document_title=rows[idx]["title"],
            chunk_index=rows[idx]["chunk_index"],
            page=rows[idx]["page"] or 0,
            content=rows[idx]["content"],
            vec_score=float(rows[idx]["vec_score"]),
            rerank_score=float(score),
        )
        for idx, score in ranked
    ]