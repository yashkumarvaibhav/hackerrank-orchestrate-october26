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
    workflow_attribution: bool = True
    retained_verification_obligations: bool = True

    def __post_init__(self):
        if self.alias_token_cap < 0:
            raise ValueError("alias token cap must be nonnegative")
        if self.attribution not in {"strict", "relaxed"}:
            raise ValueError("attribution must be strict or relaxed")
        if self.cache_dir is None:
            object.__setattr__(self, "cache_dir", self.root / ".cache" / "audit")

    @property
    def dataset(self):
        return self.root / "dataset"
