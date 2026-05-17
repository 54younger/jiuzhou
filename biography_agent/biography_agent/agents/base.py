"""Shared base for all biography pipeline agents."""

from __future__ import annotations

from pathlib import Path

_PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"


class BaseAgent:
    """Marker base class with shared prompt-loading helper."""

    def _load_prompt(self, name: str) -> str:
        path = _PROMPTS_DIR / name
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""
