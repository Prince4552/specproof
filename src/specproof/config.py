"""Settings from the environment and `.env` (see `.env.example`).

Read settings only through `get_settings()`. Secrets are `SecretStr` and never logged.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from specproof.contracts import LLMMode

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All SpecProof runtime settings. Variables use the `SPECPROOF_` prefix."""

    model_config = SettingsConfigDict(
        env_prefix="SPECPROOF_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
    )

    provider: Literal["ollama", "anthropic", "fake"] = "ollama"
    local_model: str = "qwen3:8b"
    ollama_url: str = "http://localhost:11434"
    llm_mode: LLMMode = LLMMode.AUTO
    concurrency: int = Field(default=1, ge=1, le=32)
    log_level: str = "INFO"
    log_json: bool = False
    mcp_token: SecretStr | None = None
    data_dir: Path = Path("data/raw")
    var_dir: Path = Path("var")
    max_usd_per_run: float = Field(default=5.0, ge=0)
    llm_timeout_s: float = Field(default=600.0, gt=0)
    num_ctx: int = Field(default=16384, ge=2048)
    anthropic_api_key: SecretStr | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    @field_validator("provider", "llm_mode", mode="before")
    @classmethod
    def _lowercase(cls, value: object) -> object:
        """Accept `Ollama` or `AUTO` from a hand-edited .env."""
        return value.strip().lower() if isinstance(value, str) else value

    @property
    def raw_dir(self) -> Path:
        """Folder for third-party downloads (never committed)."""
        return self.data_dir if self.data_dir.name == "raw" else self.data_dir / "raw"

    @property
    def manual_dir(self) -> Path:
        """Folder where a person saves files a site would not let us download."""
        return self.raw_dir / "manual"

    @property
    def store_dir(self) -> Path:
        return self.var_dir / "store"

    @property
    def cache_dir(self) -> Path:
        return self.var_dir / "llm_cache"

    @property
    def runs_dir(self) -> Path:
        return self.var_dir / "runs"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings (cached). Tests call `reset_settings()` after changing env vars."""
    return Settings()


def reset_settings() -> None:
    get_settings.cache_clear()
