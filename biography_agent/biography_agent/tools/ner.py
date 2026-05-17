"""Dictionary-based NER using graph node names (longest-match greedy)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from biography_agent.tools.graph import GraphStore


class EntityExtractor:
    """Find graph entity mentions in text via longest-match dictionary lookup."""

    def __init__(self, entity_names: list[str]) -> None:
        # Longest first → greedy match avoids sub-name shadowing
        self._names = sorted(set(n for n in entity_names if n), key=len, reverse=True)

    @classmethod
    def from_graph(cls, store: "GraphStore") -> "EntityExtractor":
        names: list[str] = []
        for node in store._nodes.values():
            names.append(node["id"])
            label = node.get("label", "")
            if label and label != node["id"]:
                names.append(label)
        return cls(names)

    def extract(self, text: str) -> list[dict]:
        """Return [{text, start, end}] for all non-overlapping entity mentions."""
        covered: set[int] = set()
        found: list[dict] = []

        for name in self._names:
            start = 0
            while True:
                idx = text.find(name, start)
                if idx == -1:
                    break
                end = idx + len(name)
                span = set(range(idx, end))
                if not span & covered:
                    found.append({"text": name, "start": idx, "end": end})
                    covered |= span
                start = idx + 1

        return sorted(found, key=lambda x: x["start"])

    def extract_names(self, text: str) -> list[str]:
        """Unique entity names found in text."""
        return list({e["text"] for e in self.extract(text)})
