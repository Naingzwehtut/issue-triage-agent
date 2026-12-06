"""Settings from environment variables (GitHub Action inputs map onto these)."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    max_tokens: int = 16000
    max_turns: int = 10
    # Safe by default: print the plan instead of touching GitHub.
    dry_run: bool = True
    post_comment: bool = False
    duplicate_threshold: float = 0.8
    max_open_issues: int = 300

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            model=os.getenv("TRIAGE_MODEL", cls.model),
            effort=os.getenv("TRIAGE_EFFORT", cls.effort),
            max_turns=int(os.getenv("TRIAGE_MAX_TURNS", cls.max_turns)),
            dry_run=_bool("TRIAGE_DRY_RUN", cls.dry_run),
            post_comment=_bool("TRIAGE_POST_COMMENT", cls.post_comment),
            duplicate_threshold=float(
                os.getenv("TRIAGE_DUPLICATE_THRESHOLD", cls.duplicate_threshold)
            ),
        )
