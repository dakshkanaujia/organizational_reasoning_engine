"""
Central configuration, loaded once from environment variables (.env).

Keeping every tunable in one small dataclass means the rest of the code never reads
os.environ directly -- it imports `settings`. That makes the system's knobs obvious to
anyone reading the code (Execution PRD appendix A.8).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # read .env if present; real env vars still win


def _bool_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    # LLM
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "").strip()
    llm_provider: str = os.getenv("LLM_PROVIDER", "anthropic").strip()
    llm_model: str = os.getenv("LLM_MODEL", "claude-haiku-4-5-20251001").strip()
    demo_mode: str = os.getenv("DEMO_MODE", "live").strip()  # "live" | "replay"

    # Retrieval / heuristics
    # Calibrated for MiniLM trigger-pattern matching (the PRD's 0.70 was tuned for a different
    # assumption and is far too high for this model; at 0.70 nothing transfers). See README.
    heuristic_sim_threshold: float = float(os.getenv("HEURISTIC_SIM_THRESHOLD", "0.30"))
    heuristic_dedup_threshold: float = float(os.getenv("HEURISTIC_DEDUP_THRESHOLD", "0.92"))
    embed_model: str = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2").strip()

    # Web
    allowed_origins: tuple[str, ...] = tuple(
        o.strip()
        for o in os.getenv(
            "ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173"
        ).split(",")
        if o.strip()
    )
    log_level: str = os.getenv("LOG_LEVEL", "INFO").strip().upper()

    # Paths
    sqlite_path: Path = Path(os.getenv("SQLITE_PATH", "./var/ore.db"))
    chroma_path: Path = Path(os.getenv("CHROMA_PATH", "./var/chroma"))
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data"))

    # Tuning constants used across the pipeline (kept here so they are easy to find)
    v1_top_k: int = 2            # chunks per source in V1 — deliberately lean so gaps are visible
    v2_top_k: int = 3            # baseline for non-boosted sources in V2 (boosted sources use min_per_boosted_source)
    max_chunks: int = 12         # hard cap across all sources (section 9.2)
    context_token_budget: int = 6000  # section 9.3
    excerpt_char_limit: int = 600     # section 9.3

    @property
    def is_replay(self) -> bool:
        return self.demo_mode == "replay"


settings = Settings()

# The four source collections (the heuristics collection is created separately).
SOURCE_TYPES = ["issue_tracker", "slack", "wiki", "git_log"]

GAP_TYPES = [
    "MISSING_SOURCE",
    "MISSING_CAUSAL_LINK",
    "WRONG_SCOPE",
    "WRONG_CAUSATION",
    "MISSING_CROSS_SOURCE",
]
