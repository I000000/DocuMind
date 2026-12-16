from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    grpc_port: int = 50051

    # PostgreSQL
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "documind"
    db_password: str = "documind"
    db_name: str = "documind"

    # Embeddings / reranker — ДОЛЖНЫ СОВПАДАТЬ с AI Worker
    embedding_model: str = "intfloat/multilingual-e5-large"
    embedding_device: str = "cuda"
    embedding_batch_size: int = 32
    reranker_model: str = "DiTy/cross-encoder-russian-msmarco"

    # Retrieval
    default_top_k: int = 5
    max_top_k: int = 20
    retrieve_k: int = 20

    # Ollama — дефолты 1.5b/4096 (страховка, если .env не найден)
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:1.5b-instruct"
    ollama_timeout: float = 120.0
    ollama_num_ctx: int = 4096
    ollama_keep_alive: str = "10m"
    ollama_temperature: float = 0.1

    # HuggingFace — экспортируются в os.environ в __main__.py до импорта ML
    hf_hub_offline: bool = True
    transformers_offline: bool = True
    hf_home: str = "D:/dn/documind_git/python/.cache/huggingface"

    @property
    def db_dsn(self) -> str:
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()