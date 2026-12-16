import asyncpg
from pgvector.asyncpg import register_vector

from search_service.logging import get_logger

logger = get_logger(__name__)

_pool: asyncpg.Pool | None = None


async def init_pool(dsn: str) -> None:
    global _pool
    if _pool is not None:
        return
    logger.info("postgres_pool_creating")
    _pool = await asyncpg.create_pool(
        dsn=dsn,
        min_size=2,
        max_size=10,
        command_timeout=60,
        init=_init_connection,
    )
    logger.info("postgres_pool_ready")


async def _init_connection(conn: asyncpg.Connection) -> None:
    # register_vector нужен для кодирования list[float] в тип `vector`
    # при передаче в `embedding <=> $1`.
    await register_vector(conn)


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
        logger.info("postgres_pool_closed")


def pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("postgres pool is not initialized")
    return _pool