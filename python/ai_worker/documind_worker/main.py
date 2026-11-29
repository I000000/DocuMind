import asyncio
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from documind_worker.api import health, metrics, test
from documind_worker.config import settings
from documind_worker.kafka import consumer, idempotency, producer
from documind_worker.logging import get_logger, setup_logging
from documind_worker.storage import pg

setup_logging(settings.log_level)
logger = get_logger(__name__)


def _warm_up_models() -> None:
    """
    Прогревает ML-модели в GPU до старта обработки.

    Первая загрузка E5-large занимает ~20 секунд,
    reranker'а ещё ~10–15 секунд. Если не прогреть, первый запрос
    (поиск или RAG) упрётся в эту задержку, а первый Kafka-запрос
    может выбить consumer из группы.
    """
    # noqa: PLC0415 - намеренно внутри функции, чтобы не тянуть torch на импорте main
    from documind_worker.processing import embeddings, reranker

    logger.info("warming_up_models")

    logger.info("warming_up_embedder")
    embeddings.embed_query("warmup")

    logger.info("warming_up_reranker")
    reranker.rerank("warmup", ["warmup passage"])

    logger.info("models_warmed_up")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("worker_starting", env=settings.app_env)

    await pg.init_pool()
    await idempotency.init_client()
    await producer.start_producer()

    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _warm_up_models)

    doc_consumer = consumer.DocumentConsumer()
    await doc_consumer.start()
    consume_task = asyncio.create_task(doc_consumer.run())

    yield

    logger.info("worker_stopping")
    consume_task.cancel()
    try:
        await consume_task
    except asyncio.CancelledError:
        pass

    await doc_consumer.stop()
    await producer.stop_producer()
    await idempotency.close_client()
    await pg.close_pool()


app = FastAPI(title="DocuMind AI Worker", lifespan=lifespan)
app.include_router(health.router)
app.include_router(test.router, prefix="/test", tags=["test"])
app.add_api_route("/metrics", metrics.metrics_endpoint, methods=["GET"], include_in_schema=False)


if __name__ == "__main__":
    uvicorn.run(
        "documind_worker.main:app",
        host="0.0.0.0",
        port=settings.server_port,
        reload=(settings.app_env == "development"),
    )