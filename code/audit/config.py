"""Run configuration: paths, caps and execution flags shared by all stages."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import os


@dataclass(frozen=True)
class Config:
    root: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])
    attribution: str = "relaxed"
    cache_dir: Path | None = None
    groq_model: str = field(default_factory=lambda: os.getenv("GROQ_MODEL", ""))
    max_rounds: int = 7
    max_tool_calls: int = 6
    max_tool_chars: int = 1800
    live: bool = False
    cache_only: bool = False
    llm_config: Path | None = None
    run_id: str = "audit-agent"
    run_scope: str = "full"
    token_cap: int = 200000
    execution_mode: str = "module"
    runtime_fallback: str = ""
    alias_investigation: bool = True
    alias_token_cap: int = 12000
    reviewer_token_cap: int = 4000000
    reviewer_case_token_cap: int = 45000
    reviewer_max_tool_calls: int = 1
    reviewer_max_tokens: int = 600
    workflow_attribution: bool = True
    retained_verification_obligations: bool = True

    def __post_init__(self):
        if self.alias_token_cap < 0:
            raise ValueError("alias token cap must be nonnegative")
        if min(self.reviewer_token_cap, self.reviewer_case_token_cap, self.reviewer_max_tokens) <= 0:
            raise ValueError("reviewer token limits must be positive")
        if not 0 <= self.reviewer_max_tool_calls <= 2:
            raise ValueError("reviewer allows at most two tool dispatches")
        if self.attribution not in {"strict", "relaxed"}:
            raise ValueError("attribution must be strict or relaxed")
        if self.cache_dir is None:
            object.__setattr__(self, "cache_dir", self.root / ".cache" / "audit")

    @property
    def dataset(self) -> Path:
        return self.root / "dataset"
