"""Style shot retrieval for biography writing.

Priority tiers:
  A+ — 【历史】 blocks from 缥缈录 (in-world history style)
  A  — fallback generic style if A+ pool is thin
"""

from __future__ import annotations

import json
from pathlib import Path

_SECTION_KEYWORDS: dict[str, list[str]] = {
    "起首": ["乱世", "时代", "天下", "兴替", "英雄"],
    "家世": ["家族", "父", "祖", "出身", "世子", "血脉"],
    "生平": ["征战", "救", "杀", "盟", "年", "月", "日", "遇"],
    "评价": ["后世", "史家", "谥号", "昭武", "公", "死", "临终"],
}


class StyleIndex:
    """In-memory style shot index with priority scoring."""

    def __init__(self, shots: list[dict]) -> None:
        self._shots = shots

    @classmethod
    def from_jsonl(cls, path: Path) -> "StyleIndex":
        shots = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return cls(shots)

    def retrieve(self, section_type: str, character: str = "", k: int = 3) -> list[dict]:
        """Return top-k style shots ranked by relevance to section_type and character."""
        keywords = _SECTION_KEYWORDS.get(section_type, [])

        def _score(shot: dict) -> int:
            text = shot.get("text", "")
            score = 0
            # A+ shots score higher
            if shot.get("is_history_style"):
                score += 3
            # Character mention
            if character and character in text:
                score += 2
            # Section keyword overlap
            score += sum(1 for kw in keywords if kw in text)
            return score

        ranked = sorted(self._shots, key=_score, reverse=True)
        return ranked[:k]

    def all_shots(self) -> list[dict]:
        return list(self._shots)
