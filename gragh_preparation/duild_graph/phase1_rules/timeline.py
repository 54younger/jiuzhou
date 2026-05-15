"""阶段1：事件时序链构建器

解析 {{#set: 晚于=X|早于=Y|属于=Z}} 中的时序关键字，
生成 BEFORE / BELONGS_TO 有向边。
"""
from __future__ import annotations

import re

from gragh_preparation.duild_graph.core.models import WikiPage, Relation, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor

_SET_RE = re.compile(r'\{\{#set:\s*([^}]+)\}\}', re.DOTALL)


def _parse_timeline_fields(raw: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for part in raw.split("|"):
        part = part.strip()
        if "=" in part:
            k, _, v = part.partition("=")
            k, v = k.strip(), v.strip()
            if k in ("晚于", "早于", "属于") and v:
                result.setdefault(k, []).append(v)
    return result


class TimelineExtractor(Extractor):
    """
    仅处理 entity_type == 'Event' 的节点（需先运行 TemplateExtractor）。

    生成边类型：
    - BEFORE : source 早于 target
    - BELONGS_TO : source 属于 target（上级事件）
    """

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        event_titles = {
            title for title, e in kg.entities.items()
            if e.entity_type == "Event"
        }
        page_map = {p.title: p for p in pages}

        for title in event_titles:
            page = page_map.get(title)
            if page is None:
                continue
            self._process(page, kg, event_titles)

    def _process(self, page: WikiPage, kg: KnowledgeGraph, events: set[str]) -> None:
        for m in _SET_RE.finditer(page.wikitext):
            fields = _parse_timeline_fields(m.group(1))

            # 晚于X → X BEFORE self
            for earlier in fields.get("晚于", []):
                if earlier in events:
                    kg.add_relation(Relation(
                        source=earlier,
                        target=page.title,
                        relation="BEFORE",
                        confidence=1.0,
                    ))

            # 早于Y → self BEFORE Y
            for later in fields.get("早于", []):
                if later in events:
                    kg.add_relation(Relation(
                        source=page.title,
                        target=later,
                        relation="BEFORE",
                        confidence=1.0,
                    ))

            # 属于Z → self BELONGS_TO Z
            for parent in fields.get("属于", []):
                kg.add_relation(Relation(
                    source=page.title,
                    target=parent,
                    relation="BELONGS_TO",
                    confidence=1.0,
                ))
