"""gRPC SearchService: SemanticSearch, AskQuestion, Summarize."""

from __future__ import annotations

import re
import uuid

import grpc
from documind.search.v1 import search_pb2, search_pb2_grpc
from documind_ml.retrieval import SearchHit, semantic_search

from search_service import db, ollama
from search_service.config import settings
from search_service.logging import get_logger
from search_service.prompts import NO_ANSWER_TOKEN, build_rag_prompt, build_summary_prompt

logger = get_logger(__name__)

# Фразы, которыми маленькая модель (1.5b) иногда отвечает вместо токена
# NO_ANSWER. Детекция в AskQuestion ловит и токен, и эти фразы —
# иначе has_answer будет true на естественном отказе.
_REFUSAL_PHRASES = (
    "не найдено", "не найдена", "не найдены",
    "нет информации", "нет данных",
    "не указано", "не указана", "не указан",
    "отсутствует", "отсутствуют", "не содержится",
    "not found", "no information", "no data",
)


# ---------- helpers ----------

def _validate_document_ids(raw: list[str]) -> list[str] | None:
    """Отбрасывает пустые, валидирует UUID. Возвращает None, если пусто."""
    result = []
    for d in raw:
        if not d:
            continue
        try:
            uuid.UUID(d)
        except ValueError as e:
            raise ValueError(f"invalid document_id: {d}") from e
        result.append(d)
    return result or None


def _clamp_top_k(requested: int, default: int, maximum: int) -> int:
    if requested <= 0:
        return default
    return min(requested, maximum)


def _hit_to_result(hit: SearchHit) -> search_pb2.SearchResult:
    return search_pb2.SearchResult(
        chunk_id=str(hit.chunk_id),
        document_id=hit.document_id,
        document_title=hit.document_title,
        chunk_index=hit.chunk_index,
        page=hit.page,
        content=hit.content,
        rerank_score=hit.rerank_score,
        vec_score=hit.vec_score,
    )


def _hit_to_source(hit: SearchHit) -> search_pb2.Source:
    return search_pb2.Source(
        chunk_id=str(hit.chunk_id),
        document_id=hit.document_id,
        document_title=hit.document_title,
        chunk_index=hit.chunk_index,
        page=hit.page,
        quote=hit.content[:500],
    )


def _parse_summary(text: str, max_points: int) -> tuple[str, list[str]]:
    """Парсит ответ LLM: 'Summary: ...\\n\\nKey points:\\n- ...'."""
    # Снимаем markdown-обвязку: **, __, ###, *, #
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)  # ### в начале строк
    text = text.replace("**", "").replace("__", "").strip()

    summary = text
    key_points: list[str] = []

    m = re.search(
        r"^(?:key\s*points|ключевые\s+(?:тезисы|моменты|пункты))\s*:",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if m:
        summary_part = text[: m.start()].strip()
        sm = re.search(
            r"(?:summary|содержание|краткое\s+содержание|сумм?аризация)\s*:",
            summary_part,
            re.IGNORECASE | re.MULTILINE,
        )
        if sm:
            summary_part = summary_part[sm.end():]
        summary = summary_part.strip() or text

        for line in text[m.end():].splitlines():
            line = re.sub(r"^[-*•]\s+|^\d+[.)]\s+", "", line.strip()).strip()
            if not line or len(line) < 5:
                continue
            if re.match(r"^[A-Za-zА-Яа-яЁё\s]+:\s*$", line):
                continue
            key_points.append(line)
            if len(key_points) >= max_points:
                break
    else:
        summary_clean = re.sub(
            r"^(?:summary|содержание|краткое\s+содержание)\s*:\s*",
            "", text, flags=re.IGNORECASE,
        ).strip()
        summary = summary_clean or text

    return summary, key_points[:max_points]


# ---------- service ----------

class SearchServiceServer(search_pb2_grpc.SearchServiceServicer):

    async def SemanticSearch(self, request, context):
        top_k = _clamp_top_k(request.top_k, settings.default_top_k, settings.max_top_k)
        try:
            document_ids = _validate_document_ids(request.document_ids)
        except ValueError as e:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(e))
            return

        logger.info(
            "semantic_search_request",
            query=request.query,
            top_k=top_k,
            document_ids=document_ids,
        )

        try:
            async with db.pool().acquire() as conn:
                hits = await semantic_search(
                    conn,
                    request.query,
                    model_name=settings.embedding_model,
                    device=settings.embedding_device,
                    reranker_model_name=settings.reranker_model,
                    batch_size=settings.embedding_batch_size,
                    top_k=top_k,
                    retrieve_k=settings.retrieve_k,
                    document_ids=document_ids,
                )
        except Exception as e:
            logger.exception("semantic_search_failed", error=str(e))
            await context.abort(grpc.StatusCode.INTERNAL, f"search failed: {e}")
            return

        return search_pb2.SemanticSearchResponse(
            results=[_hit_to_result(h) for h in hits],
            total_found=len(hits),
        )

    async def AskQuestion(self, request, context):
        top_k = _clamp_top_k(request.top_k, settings.default_top_k, settings.max_top_k)
        try:
            document_ids = _validate_document_ids(request.document_ids)
        except ValueError as e:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(e))
            return

        logger.info(
            "ask_question_request",
            question=request.question,
            top_k=top_k,
            document_ids=document_ids,
        )

        # 1. Retrieval
        try:
            async with db.pool().acquire() as conn:
                hits = await semantic_search(
                    conn,
                    request.question,
                    model_name=settings.embedding_model,
                    device=settings.embedding_device,
                    reranker_model_name=settings.reranker_model,
                    batch_size=settings.embedding_batch_size,
                    top_k=top_k,
                    retrieve_k=settings.retrieve_k,
                    document_ids=document_ids,
                )
        except Exception as e:
            logger.exception("ask_question_retrieval_failed", error=str(e))
            await context.abort(grpc.StatusCode.INTERNAL, f"retrieval failed: {e}")
            return

        if not hits:
            return search_pb2.AskQuestionResponse(
                answer="В документах не найдено релевантных фрагментов по этому вопросу.",
                sources=[],
                has_answer=False,
                model=settings.ollama_model,
                duration_ms=0,
            )

        # 2. LLM
        prompt = build_rag_prompt(request.question, hits)
        try:
            result = await ollama.generate(prompt)
        except Exception as e:
            logger.exception("ask_question_llm_failed", error=str(e))
            await context.abort(grpc.StatusCode.INTERNAL, f"LLM failed: {e}")
            return

        # Детекция отказа:
        # 1) модель вернула маркер NO_ANSWER (правильный путь);
        # 2) модель написала естественный отказ ("не найдено", "нет данных" и т.п.);
        # 3) пустой ответ.
        # 1.5b иногда игнорирует токен — ловим и фразы, иначе has_answer=true
        # на естественном отказе (проверено на вопросе про Rust).
        normalized = result.text.strip().upper()
        lowered = result.text.strip().lower()

        is_no_answer = (
            NO_ANSWER_TOKEN in normalized
            or not normalized
            or any(p in lowered for p in _REFUSAL_PHRASES)
        )

        if is_no_answer:
            answer = "В документах не найдено информации по этому вопросу."
            has_answer = False
            sources: list[search_pb2.Source] = []   # при отказе источники не показываем
        else:
            answer = result.text
            has_answer = True
            sources = [_hit_to_source(h) for h in hits]

        logger.info(
            "ask_question_done",
            has_answer=has_answer,
            duration_ms=result.duration_ms,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            # raw_model_output важен для дебага: видно, что модель реально сказала,
            # даже если мы это отбросили как NO_ANSWER.
            raw_model_output=result.text[:300] if result.text else None,
            answer_preview=answer[:200] if answer else None,
        )

        return search_pb2.AskQuestionResponse(
            answer=answer,
            sources=sources,
            has_answer=has_answer,
            model=result.model,
            duration_ms=result.duration_ms,
        )

    async def Summarize(self, request, context):
        if not request.document_id:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "document_id is required")
            return

        try:
            doc_uuid = uuid.UUID(request.document_id)
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid document_id")
            return

        max_points = request.max_points if request.max_points > 0 else 5
        max_points = min(max_points, 10)

        logger.info(
            "summarize_request",
            document_id=request.document_id,
            max_points=max_points,
        )

        # 1. Получаем все чанки документа
        try:
            async with db.pool().acquire() as conn:
                doc_row = await conn.fetchrow(
                    "SELECT title FROM documents WHERE id = $1", doc_uuid,
                )
                if doc_row is None:
                    await context.abort(grpc.StatusCode.NOT_FOUND, "document not found")
                    return

                chunk_rows = await conn.fetch(
                    """
                    SELECT content FROM document_chunks
                    WHERE document_id = $1
                    ORDER BY chunk_index
                    """,
                    doc_uuid,
                )
        except Exception as e:
            logger.exception("summarize_db_failed", error=str(e))
            await context.abort(grpc.StatusCode.INTERNAL, f"db failed: {e}")
            return

        if not chunk_rows:
            return search_pb2.SummarizeResponse(
                summary="",
                key_points=[],
                model=settings.ollama_model,
                duration_ms=0,
            )

        # 2. Ограничиваем контекст, чтобы уложиться в num_ctx=4096.
        # ~3 chars/token для русского → 15000 chars ≈ 5000 токенов. Запас на промпт + ответ.
        chunks = [r["content"] for r in chunk_rows]
        total_chars = sum(len(c) for c in chunks)
        if total_chars > 15000:
            ratio = 15000 / total_chars
            chunks = [c[: int(len(c) * ratio)] for c in chunks]

        prompt = build_summary_prompt(doc_row["title"], chunks, max_points)
        try:
            result = await ollama.generate(prompt)
        except Exception as e:
            logger.exception("summarize_llm_failed", error=str(e))
            await context.abort(grpc.StatusCode.INTERNAL, f"LLM failed: {e}")
            return

        summary, key_points = _parse_summary(result.text, max_points)

        logger.info(
            "summarize_done",
            document_id=request.document_id,
            duration_ms=result.duration_ms,
            key_points_count=len(key_points),
        )

        return search_pb2.SummarizeResponse(
            summary=summary,
            key_points=key_points,
            model=result.model,
            duration_ms=result.duration_ms,
        )