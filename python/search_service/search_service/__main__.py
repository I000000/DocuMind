"""Entry point: python -m search_service."""

import asyncio
import os
import sys

from search_service.config import settings

if settings.hf_hub_offline:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
if settings.transformers_offline:
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
if settings.hf_home:
    os.environ.setdefault("HF_HOME", settings.hf_home)

import grpc  # noqa: E402
from grpc_health.v1 import health, health_pb2, health_pb2_grpc  # noqa: E402
from grpc_reflection.v1alpha import reflection  # noqa: E402

from documind.search.v1 import search_pb2, search_pb2_grpc  # noqa: E402
from documind_ml import embeddings, reranker  # noqa: E402

from search_service import db, ollama  # noqa: E402
from search_service.logging import get_logger, setup_logging  # noqa: E402
from search_service.server import SearchServiceServer  # noqa: E402


def _warm_up_models() -> None:
    """Прогревает embedder и reranker, чтобы первый запрос был быстрым.

    Search Service — долгоживущий сервер с одним сценарием (RAG).
    Лучше потратить время на старте один раз, чем заставлять первого
    пользователя ждать загрузки моделей или получать DeadlineExceeded.
    """
    logger = get_logger(__name__)

    logger.info("warming_up_models")
    logger.info("warming_up_embedder")
    embeddings.embed_query(
        "warmup",
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )
    logger.info("warming_up_reranker")
    reranker.rerank(
        "warmup",
        ["warmup passage"],
        model_name=settings.reranker_model,
        device=settings.embedding_device,
    )
    logger.info("models_warmed_up")


async def _serve() -> None:
    setup_logging(settings.log_level)
    logger = get_logger(__name__)

    logger.info("search_service_starting", env=settings.app_env, port=settings.grpc_port)

    await db.init_pool(settings.db_dsn)

    # ── 1. Warm-up ML-моделей (E5 + reranker) ──
    # Блокирующие импорты + forward pass. Запускаем в отдельном потоке,
    # чтобы не блокировать event loop.
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _warm_up_models)

    # ── 2. Warm-up Ollama ──
    # Прогревает LLM, чтобы первый AskQuestion не ждал загрузки.
    # Ограничиваем 90 секундами: если Ollama недоступна или VRAM занят —
    # не блокируем старт сервиса. SemanticSearch (без LLM) при этом
    # полностью работоспособен, а RAG заработает, когда Ollama поднимется.
    logger.info("warming_up_ollama")
    try:
        await asyncio.wait_for(ollama.warm_up(), timeout=180.0)
        logger.info("ollama_warmed_up")
    except asyncio.TimeoutError:
        logger.warning("ollama_warm_up_timeout", timeout_seconds=180)
    except Exception as e:
        logger.warning("ollama_warm_up_failed", error=str(e))

    # ── 3. gRPC сервер ──
    server = grpc.aio.server(
        options=[
            ("grpc.max_receive_message_length", 16 * 1024 * 1024),
            ("grpc.max_send_message_length", 16 * 1024 * 1024),
        ],
    )

    search_pb2_grpc.add_SearchServiceServicer_to_server(SearchServiceServer(), server)

    health_servicer = health.aio.HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(health_servicer, server)

    # Reflection — чтобы grpcurl мог ходить без -proto (и grpc-ui работал).
    service_names = (
        search_pb2.DESCRIPTOR.services_by_name["SearchService"].full_name,
        health_pb2.DESCRIPTOR.services_by_name["Health"].full_name,
        reflection.SERVICE_NAME,
    )
    reflection.enable_server_reflection(service_names, server)

    server.add_insecure_port(f"[::]:{settings.grpc_port}")
    await server.start()
    await health_servicer.set("", health_pb2.HealthCheckResponse.SERVING)
    logger.info("search_service_started", port=settings.grpc_port)

    try:
        await server.wait_for_termination()
    finally:
        logger.info("search_service_stopping")
        await health_servicer.set("", health_pb2.HealthCheckResponse.NOT_SERVING)
        await server.stop(grace=5)
        await ollama.close_client()
        await db.close_pool()
        logger.info("search_service_stopped")


def main() -> int:
    try:
        asyncio.run(_serve())
    except KeyboardInterrupt:
        return 0
    except Exception as e:
        print(f"fatal: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())