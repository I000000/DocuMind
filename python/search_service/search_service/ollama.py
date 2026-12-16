"""HTTP client для Ollama /api/generate."""

import time
from dataclasses import dataclass

import httpx

from search_service.config import settings
from search_service.logging import get_logger

logger = get_logger(__name__)

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            base_url=settings.ollama_url,
            timeout=settings.ollama_timeout,
        )
    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


@dataclass(frozen=True)
class GenerateResult:
    text: str
    model: str
    duration_ms: int
    prompt_tokens: int
    completion_tokens: int


async def generate(prompt: str) -> GenerateResult:
    """Отправляет prompt в Ollama и возвращает сгенерированный текст."""
    start = time.monotonic()
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        # keep_alive per-request: RAG-запросы держат модель дольше дефолта (5m).
        # Через 10 минут простоя Ollama выгрузится, освобождая VRAM для AI Worker.
        "keep_alive": settings.ollama_keep_alive,
        "options": {
            "num_ctx": settings.ollama_num_ctx,
            "temperature": settings.ollama_temperature,
        },
    }
    resp = await client().post("/api/generate", json=payload)
    resp.raise_for_status()
    data = resp.json()
    elapsed_ms = int((time.monotonic() - start) * 1000)
    return GenerateResult(
        text=data.get("response", "").strip(),
        model=data.get("model", settings.ollama_model),
        duration_ms=elapsed_ms,
        prompt_tokens=data.get("prompt_eval_count", 0),
        completion_tokens=data.get("eval_count", 0),
    )

async def warm_up() -> None:
    """Прогревает модель в VRAM."""
    await generate("warmup")