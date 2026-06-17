"""Configuration helpers for the job application agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: str | Path = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return

    with env_path.open("r", encoding="utf-8") as file:
        for line in file:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(frozen=True)
class AgentConfig:
    dry_run: bool = True
    require_confirmation: bool = True
    allow_real_submit: bool = False
    max_applications_per_run: int = 5
    min_match_score: float = 0.35
    output_dir: Path = Path("outputs/applications")

    @classmethod
    def from_env(cls) -> "AgentConfig":
        load_dotenv()
        return cls(
            dry_run=_env_bool("JOB_AGENT_DRY_RUN", True),
            require_confirmation=_env_bool("JOB_AGENT_REQUIRE_CONFIRMATION", True),
            allow_real_submit=_env_bool("JOB_AGENT_ALLOW_REAL_SUBMIT", False),
            max_applications_per_run=_env_int("JOB_AGENT_MAX_APPLICATIONS_PER_RUN", 5),
            min_match_score=_env_float("JOB_AGENT_MIN_MATCH_SCORE", 0.35),
            output_dir=Path(os.getenv("JOB_AGENT_OUTPUT_DIR", "outputs/applications")),
        )
