"""Role → model routing from `config/models.yaml`. Change models there, never in code."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from specproof.config import REPO_ROOT, Settings
from specproof.errors import InvalidInputError

ROLES = ("extract_fast", "extract_strong", "judge", "writer", "baseline")
MODELS_YAML = REPO_ROOT / "config" / "models.yaml"


@dataclass(frozen=True)
class Route:
    role: str
    provider: str
    model: str
    params: dict[str, Any] = field(default_factory=dict)


def load_models_config(path: Path = MODELS_YAML) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


class Router:
    """Resolve a role to (provider, model, params)."""

    def __init__(self, settings: Settings, config: dict[str, Any] | None = None) -> None:
        self.settings = settings
        self.config = config if config is not None else load_models_config()

    def route(self, role: str) -> Route:
        if role not in ROLES:
            raise InvalidInputError(f"unknown model role {role!r}; expected one of {ROLES}")
        provider = self.settings.provider
        if provider == "ollama":
            ocfg = self.config.get("ollama", {}) or {}
            choice = (self.config.get("roles", {}) or {}).get(role, "local")
            model = self.settings.local_model if choice == "local" else str(choice)
            if choice == "local" and ocfg.get("model_env"):
                model = os.environ.get(str(ocfg["model_env"]), model) or model
            options = {**(ocfg.get("options") or {})}
            options["num_ctx"] = self.settings.num_ctx or options.get("num_ctx", 16384)
            params: dict[str, Any] = {"options": options, "think": ocfg.get("think", False)}
            params.update((ocfg.get("role_params") or {}).get(role, {}))
            return Route(role=role, provider="ollama", model=model, params=params)
        if provider == "anthropic":
            models = self.config.get("anthropic_optional", {}) or {}
            return Route(role=role, provider="anthropic", model=str(models.get(role, "")))
        return Route(role=role, provider="fake", model="fake-model")

    def models_by_role(self) -> dict[str, str]:
        return {role: self.route(role).model for role in ROLES}
