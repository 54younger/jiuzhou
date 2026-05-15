"""阶段1：模板解析器

从 wikitext 中提取：
- {{条目分类|...}} → 推断实体类型
- {{#set: key=value|...}} → 提取属性（时代、来源等）
"""
from __future__ import annotations

import re

from gragh_preparation.duild_graph.core.models import WikiPage, Entity, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor

CATEGORY_TYPE_MAP: dict[str, str] = {
    "人物": "Person",    "人族人物": "Person", "华族人物": "Person",
    "羽族人物": "Person","风族人物": "Person", "蛮族人物": "Person",
    "北陆人物": "Person","角色": "Person",
    "王朝": "Kingdom",   "国家": "Kingdom",    "朝代": "Kingdom",
    "势力": "Faction",   "阵营": "Faction",
    "地点": "Place",     "地理": "Place",      "地名": "Place",
    "种族": "Tribe",     "族群": "Tribe",
    "器物": "Artifact",  "武器": "Artifact",   "宝物": "Artifact",
    "法术": "Skill",     "武技": "Skill",      "技能": "Skill",
    "作品": "Work",      "书籍": "Work",
    "事件": "Event",     "战役": "Event",      "战争": "Event",
    "组织": "Organization", "门派": "Organization",
}

_CATEGORY_RE = re.compile(r'\{\{条目分类([^}]*)\}\}', re.DOTALL)
_SET_RE      = re.compile(r'\{\{#set:\s*([^}]+)\}\}',  re.DOTALL)


def _infer_type(params: list[str], title: str) -> str:
    for p in params:
        for key, typ in CATEGORY_TYPE_MAP.items():
            if key in p:
                return typ
    if any(w in title for w in ["王朝", "国", "朝"]):
        return "Kingdom"
    if any(w in title for w in ["录", "传", "志", "记"]):
        return "Work"
    return "Concept"


def _parse_set(raw: str) -> dict[str, list[str]]:
    props: dict[str, list[str]] = {}
    for part in raw.split("|"):
        part = part.strip()
        if "=" in part:
            k, _, v = part.partition("=")
            k, v = k.strip(), v.strip()
            if k and v:
                props.setdefault(k, []).append(v)
    return props


class TemplateExtractor(Extractor):
    """解析 {{条目分类}} 和 {{#set}}，创建带类型和属性的实体节点。"""

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        for page in pages:
            etype, props = self._parse(page.wikitext, page.title)
            kg.add_entity(Entity(
                id=page.title,
                label=page.title,
                entity_type=etype,
                properties=props,
                sources=[str(page.page_id)],
            ))

    def _parse(self, wikitext: str, title: str) -> tuple[str, dict]:
        params: list[str] = []
        for m in _CATEGORY_RE.finditer(wikitext):
            for part in m.group(1).split("|"):
                part = part.strip()
                if part and "=" not in part:
                    params.append(part)

        etype = _infer_type(params, title)

        props: dict[str, list[str]] = {}
        for m in _SET_RE.finditer(wikitext):
            for k, vs in _parse_set(m.group(1)).items():
                props.setdefault(k, []).extend(vs)

        if params:
            props["categories"] = params

        return etype, props
