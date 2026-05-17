"""BM25-based scene retrieval index over 缥缈录 narrative chunks."""

from __future__ import annotations

import json
import re
from pathlib import Path


def _tokenize(text: str) -> list[str]:
    return list(re.sub(r"\s+", "", text))


class SceneIndex:
    """Character-filtered BM25 retrieval for narrative scene chunks."""

    def __init__(self, chunks: list[dict]) -> None:
        try:
            from rank_bm25 import BM25Okapi
        except ImportError:
            raise ImportError("rank-bm25 required: pip install rank-bm25")

        self._chunks = chunks
        corpus = [_tokenize(c["text"]) for c in chunks]
        self._bm25 = BM25Okapi(corpus)

        # Build inverted index: person_id → [chunk indices]
        self._char_idx: dict[str, list[int]] = {}
        for i, chunk in enumerate(chunks):
            for pid in chunk.get("person_ids", []):
                self._char_idx.setdefault(pid, []).append(i)

    @classmethod
    def from_jsonl(cls, path: Path) -> "SceneIndex":
        chunks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return cls(chunks)

    def retrieve(self, character: str, event_hint: str = "", k: int = 3) -> list[dict]:
        """Return top-k scene chunks for character, optionally filtered by event hint."""
        candidate_indices = self._char_idx.get(character, [])
        if not candidate_indices:
            return []

        query = _tokenize(f"{character} {event_hint}") if event_hint else _tokenize(character)
        scores = self._bm25.get_scores(query)

        ranked = sorted(candidate_indices, key=lambda i: scores[i], reverse=True)
        return [self._chunks[i] for i in ranked[:k]]

    def retrieve_multi(self, characters: list[str], event_hint: str = "", k: int = 5) -> list[dict]:
        """Retrieve for multiple characters, deduplicated."""
        seen: set[str] = set()
        results: list[dict] = []
        for char in characters:
            for chunk in self.retrieve(char, event_hint, k=k):
                if chunk["id"] not in seen:
                    seen.add(chunk["id"])
                    results.append(chunk)
        return results[:k]
