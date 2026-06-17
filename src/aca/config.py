"""Central configuration, loaded from the environment (and an optional .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

try:  # .env is a convenience for local dev, not a hard dependency.
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


@dataclass
class Config:
    anthropic_api_key: str
    model: str
    max_iterations: int
    # Sandbox knobs (see sandbox.py).
    sandbox_image: str
    sandbox_memory: str
    sandbox_cpus: str
    sandbox_timeout: int
    # Only needed when opening a real PR.
    github_token: Optional[str]

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
            model=os.environ.get("ACA_MODEL", "claude-sonnet-4-6"),
            max_iterations=int(os.environ.get("ACA_MAX_ITERATIONS", "4")),
            sandbox_image=os.environ.get("ACA_SANDBOX_IMAGE", "aca-sandbox:latest"),
            sandbox_memory=os.environ.get("ACA_SANDBOX_MEMORY", "512m"),
            sandbox_cpus=os.environ.get("ACA_SANDBOX_CPUS", "1.0"),
            sandbox_timeout=int(os.environ.get("ACA_SANDBOX_TIMEOUT", "120")),
            github_token=os.environ.get("GITHUB_TOKEN"),
        )

    def require_api_key(self) -> None:
        if not self.anthropic_api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key, "
                "or export it in your shell."
            )
