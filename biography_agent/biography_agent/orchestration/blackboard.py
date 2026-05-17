"""Blackboard — shared mutable state for the biography pipeline.

Stores per-section drafts, critique results, and the final committed text.
Writes the finished biography to disk as both JSON and Markdown.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from biography_agent.config import OUTPUT_DIR

_SECTION_ORDER = ["起首", "家世", "生平", "评价"]


class Blackboard:
    """Central state store for one biography run."""

    def __init__(self, character: str) -> None:
        self.character = character
        self._sections: dict[str, dict[str, Any]] = {
            name: {"draft": "", "critique_F": None, "critique_S": None, "final": ""}
            for name in _SECTION_ORDER
        }
        self._report: dict[str, Any] = {
            "character": character,
            "total_tokens": 0,
            "revision_counts": {name: 0 for name in _SECTION_ORDER},
            "hallucination_flags": 0,
            "style_warnings": 0,
        }

    # ── Section state ─────────────────────────────────────────────────────────

    def set_draft(self, section_name: str, text: str, tokens: int = 0) -> None:
        self._sections[section_name]["draft"] = text
        self._report["total_tokens"] += tokens

    def set_critique(self, section_name: str, mode: str, result: dict) -> None:
        key = f"critique_{mode}"
        self._sections[section_name][key] = result
        if mode == "F" and not result.get("pass"):
            self._report["hallucination_flags"] += 1
        if mode == "S" and not result.get("pass"):
            self._report["style_warnings"] += 1

    def commit_section(self, section_name: str, text: str) -> None:
        self._sections[section_name]["final"] = text

    def increment_revision(self, section_name: str) -> None:
        self._report["revision_counts"][section_name] += 1

    def get_draft(self, section_name: str) -> str:
        return self._sections[section_name]["draft"]

    def get_final(self, section_name: str) -> str:
        return self._sections[section_name]["final"]

    def is_section_committed(self, section_name: str) -> bool:
        return bool(self._sections[section_name]["final"])

    # ── Output ────────────────────────────────────────────────────────────────

    def biography_text(self) -> str:
        parts = []
        for name in _SECTION_ORDER:
            text = self._sections[name]["final"] or self._sections[name]["draft"]
            if text:
                parts.append(f"## {name}\n\n{text}")
        return f"# {self.character}传\n\n" + "\n\n".join(parts)

    def report(self) -> dict:
        return dict(self._report)

    def save(self, output_dir: Path = OUTPUT_DIR) -> tuple[Path, Path]:
        """Save biography as .md and report as .json. Returns (md_path, json_path)."""
        output_dir.mkdir(parents=True, exist_ok=True)
        md_path = output_dir / f"{self.character}_biography.md"
        json_path = output_dir / f"{self.character}_report.json"

        md_path.write_text(self.biography_text(), encoding="utf-8")

        full_data = {
            "character": self.character,
            "sections": self._sections,
            "report": self._report,
        }
        json_path.write_text(
            json.dumps(full_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        return md_path, json_path
