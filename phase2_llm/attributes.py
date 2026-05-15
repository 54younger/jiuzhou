"""阶段2：LLM实体属性补全器"""
from __future__ import annotations
import json, re
from core.models import WikiPage, KnowledgeGraph
from core.interfaces import Extractor, LLMBackend

from tqdm.auto import tqdm

_CLEAN_RES = [
    re.compile(r'<ref[^>]*>.*?</ref>', re.DOTALL),
    re.compile(r'\{\{[^}]+\}\}'),
    re.compile(r'\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]'),
]

PROMPT = (
    "从以下九州 wiki 词条中提取结构化属性。\n\n"
    "词条标题：{title}\n词条内容：{text}\n\n"
    '以 JSON 格式返回（不确定则留空）：\n'
    '{{"race":"种族","faction":"阵营","era":"时代",'
    '"title_honor":"封号","position":"职位","summary":"一句话简介(≤50字)"}}\n\n'
    "只返回JSON。"
)


def _clean(wikitext: str) -> str:
    text = _CLEAN_RES[0].sub("", wikitext)
    text = _CLEAN_RES[1].sub("", text)
    return _CLEAN_RES[2].sub(r"\1", text).strip()


class LLMAttributeEnricher(Extractor):
    def __init__(self, backend: LLMBackend, min_chars: int = 50) -> None:
        self.backend   = backend
        self.min_chars = min_chars

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        page_map = {p.title: p for p in pages}
        persons  = [
            (title, entity)
            for title, entity in kg.entities.items()
            if entity.entity_type == "Person"
            and title in page_map
            and len(_clean(page_map[title].wikitext)) >= self.min_chars
        ]
        enriched = 0

        bar = tqdm(persons, desc="2-b 属性补全", unit="人物")
        for title, entity in bar:
            bar.set_postfix(title=title[:12], enriched=enriched)
            clean = _clean(page_map[title].wikitext)
            try:
                raw  = self.backend.complete(PROMPT.format(title=title, text=clean[:1500]))
                data = self._parse(raw)
            except Exception:
                continue
            added = False
            for field in ("race", "faction", "era", "title_honor", "position", "summary"):
                val = data.get(field, "").strip()
                if val:
                    entity.properties[field] = val
                    added = True
            if added:
                enriched += 1

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            if m:
                return json.loads(m.group())
        except Exception:
            pass
        return {}
