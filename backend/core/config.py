from importlib.util import find_spec
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEX_", env_file=BASE / ".env", extra="ignore")
    retrieval: Literal["hybrid", "compact", "keyword"] = (
        "compact" if find_spec("onnxruntime") and find_spec("faiss")
        else "hybrid" if find_spec("sentence_transformers") and find_spec("faiss")
        else "keyword"
    )
    ollama: bool = False
    uploads: bool = True
    max_bytes: int = 5 * 1024 * 1024
    max_pages: int = 50
    max_passages: int = 300


settings = Settings()
