"""Configuration for the commute-brief study pipeline."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SectionBudget:
    """Target reading-time allocation (minutes) across the 40-minute bus ride."""

    book_chapter: int = 20
    dsa_pattern: int = 12
    interview_drill: int = 8

    @property
    def total(self) -> int:
        return self.book_chapter + self.dsa_pattern + self.interview_drill


@dataclass
class BriefConfig:
    """Runtime settings for commute-brief generation, synthesis, and export."""

    target_minutes: int = 40
    words_per_minute: int = 180
    budget: SectionBudget = field(default_factory=SectionBudget)

    # Hybrid LLM synthesis settings (optional; offline mode always works)
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"
    ollama_timeout_seconds: int = 90
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"

    # Storage paths
    output_dir: Path = field(default_factory=lambda: Path("output"))
    obsidian_vault_dir: Path | None = None
    state_file: Path = field(default_factory=lambda: Path("data/state.json"))
    library_file: Path = field(default_factory=lambda: Path("data/ingested_library.json"))

    # Spaced repetition Leitner/SM-2 review schedule in days
    review_intervals_days: tuple[int, ...] = (1, 3, 7, 14)

    @classmethod
    def from_env(
        cls,
        *,
        base_dir: Path | None = None,
        config_file: Path | None = None,
    ) -> BriefConfig:
        """Load configuration from optional TOML file and environment overrides."""
        root = base_dir or Path.cwd()
        cfg = cls(
            output_dir=root / "output",
            state_file=root / "data" / "state.json",
            library_file=root / "data" / "ingested_library.json",
            ollama_host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
            ollama_model=os.environ.get("COMMUTE_BRIEF_OLLAMA_MODEL", "qwen2.5-coder:7b"),
            gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
            gemini_model=os.environ.get("COMMUTE_BRIEF_GEMINI_MODEL", "gemini-2.0-flash"),
        )

        obsidian_env = os.environ.get("COMMUTE_BRIEF_OBSIDIAN_DIR")
        if obsidian_env:
            cfg.obsidian_vault_dir = Path(obsidian_env).expanduser()

        if config_file and config_file.exists():
            with config_file.open("rb") as fh:
                raw = tomllib.load(fh)
            cfg.target_minutes = int(raw.get("target_minutes", cfg.target_minutes))
            cfg.words_per_minute = int(raw.get("words_per_minute", cfg.words_per_minute))
            if "ollama_host" in raw:
                cfg.ollama_host = str(raw["ollama_host"])
            if "ollama_model" in raw:
                cfg.ollama_model = str(raw["ollama_model"])
            if "output_dir" in raw:
                cfg.output_dir = Path(raw["output_dir"]).expanduser()
            if "obsidian_vault_dir" in raw and raw["obsidian_vault_dir"]:
                cfg.obsidian_vault_dir = Path(raw["obsidian_vault_dir"]).expanduser()
            if "state_file" in raw:
                cfg.state_file = Path(raw["state_file"]).expanduser()
            if "library_file" in raw:
                cfg.library_file = Path(raw["library_file"]).expanduser()
            if "budget" in raw and isinstance(raw["budget"], dict):
                b = raw["budget"]
                cfg.budget = SectionBudget(
                    book_chapter=int(b.get("book_chapter", 20)),
                    dsa_pattern=int(b.get("dsa_pattern", 12)),
                    interview_drill=int(b.get("interview_drill", 8)),
                )

        return cfg
