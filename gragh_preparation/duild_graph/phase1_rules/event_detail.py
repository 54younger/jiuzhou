"""阶段1：事件详情抽取器

从 Event 词条中专门提取：
- [[事件时间::...]] → 事件时间
- [[事件具体时间::...]] → 具体时间（日期）
- [[详细描述::...]] → 事件描述
- <ref>...</ref> → 参考资料来源
"""
from __future__ import annotations

import re
from gragh_preparation.duild_graph.core.models import WikiPage, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor


class EventDetailExtractor(Extractor):
    """
    从事件词条 wikitext 中提取详细信息。

    提取内容存入 properties：
    - event_time: 时间（如"圣王八年"）
    - event_date: 具体日期（如"三月初八"）
    - description: 详细描述
    - references: 参考资料来源列表
    """

    # wiki link 内部链接：[[key::value]]
    _WIKI_LINK_RE = re.compile(r'\[\[([^:]+)::([^\]]+)\]\]')
    # ref 标签（使用非贪心匹配处理ref内容中可能包含的<...>）
    _REF_RE = re.compile(r'<ref[^>]*>(.*?)</ref>', re.DOTALL)

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        page_map = {p.title: p for p in pages}

        for event_title, entity in kg.entities.items():
            if entity.entity_type != "Event":
                continue

            page = page_map.get(event_title)
            if page is None:
                continue

            self._process(page, entity)

    def _process(self, page: WikiPage, entity) -> None:
        """提取单个事件的详细信息"""
        wikitext = page.wikitext

        # 提取 wiki link 内容：事件时间、具体时间、详细描述
        for m in self._WIKI_LINK_RE.finditer(wikitext):
            key, val = m.group(1).strip(), m.group(2).strip()

            if key == "事件时间" and val:
                entity.properties["event_time"] = val
            elif key == "事件具体时间" and val:
                entity.properties["event_date"] = val
            elif key == "详细描述" and val:
                entity.properties["description"] = val

        # 提取参考资料 <ref>...</ref>
        refs = []
        for m in self._REF_RE.finditer(wikitext):
            ref_text = m.group(1).strip()
            if ref_text:
                refs.append(ref_text)

        if refs:
            entity.properties["references"] = refs
