"""阶段1：事件-人物关联抽取器

扫描 Event 词条的 wikitext，寻找已知人物名称。
若人物名出现在事件描述中，则添加 Person → Event 的「参与」边。
"""
from __future__ import annotations

import re
from gragh_preparation.duild_graph.core.models import WikiPage, Relation, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor


class EventPersonExtractor(Extractor):
    """
    规则：事件词条文本中若出现已知人物名，则建立「参与」关系。

    前提：TemplateExtractor 已运行（实体类型已推断）。

    source: Person title
    target: Event  title
    relation: 参与
    confidence: 1.0（人名精确匹配）
    """

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        person_names = {
            title for title, e in kg.entities.items()
            if e.entity_type == "Person"
        }
        event_titles = {
            title for title, e in kg.entities.items()
            if e.entity_type == "Event"
        }
        if not person_names or not event_titles:
            return

        # 按名称长度降序排列，避免短名被长名子集误匹配
        sorted_names = sorted(person_names, key=len, reverse=True)
        pattern = re.compile("|".join(re.escape(n) for n in sorted_names))

        page_map = {p.title: p for p in pages}

        for event_title in event_titles:
            page = page_map.get(event_title)
            if page is None:
                continue

            text = page.wikitext
            seen: set[str] = set()
            for m in pattern.finditer(text):
                person = m.group()
                if person == event_title or person in seen:
                    continue
                seen.add(person)
                kg.add_relation(Relation(
                    source=person,
                    target=event_title,
                    relation="参与",
                    confidence=1.0,
                    evidence=_snippet(text, m.start()),
                ))


def _snippet(text: str, idx: int, window: int = 40) -> str:
    start = max(0, idx - window)
    end   = min(len(text), idx + window)
    return text[start:end].replace("\n", " ")
