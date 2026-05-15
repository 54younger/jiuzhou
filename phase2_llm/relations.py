"""阶段2：LLM关系三元组抽取器"""
from __future__ import annotations
import json, re
from core.models import WikiPage, Relation, KnowledgeGraph
from core.interfaces import Extractor, LLMBackend

from tqdm.auto import tqdm

_CLEAN_RES = [
    re.compile(r'<ref[^>]*>.*?</ref>', re.DOTALL),
    re.compile(r'\{\{[^}]+\}\}'),
    re.compile(r'\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]'),
]

PROMPT = """你是九州奇幻世界的知识图谱专家。从下面的 wiki 词条中抽取人物关系三元组。

词条标题：{title}
词条内容：
{text}

以 JSON 数组格式返回，每项包含：
- subject: 主体（人物名）
- relation: 关系类型（父子/母子/兄弟/姐妹/婚姻/师徒/君臣/效忠/敌对/盟友）
- object: 客体（人物名）
- confidence: 置信度（1.0明确陈述, 0.8强暗示, 0.6合理推断）

只返回JSON数组，不要解释。"""


def _clean(wikitext: str) -> str:
    text = _CLEAN_RES[0].sub('', wikitext)
    text = _CLEAN_RES[1].sub('', text)
    return _CLEAN_RES[2].sub(r'\1', text).strip()


class LLMRelationExtractor(Extractor):
    def __init__(self, backend: LLMBackend, min_chars: int = 300, min_confidence: float = 0.6) -> None:
        self.backend        = backend
        self.min_chars      = min_chars
        self.min_confidence = min_confidence

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        candidates = [p for p in pages if len(_clean(p.wikitext)) >= self.min_chars]
        new_rels   = 0

        bar = tqdm(candidates, desc="2-a 关系抽取", unit="词条")
        for page in bar:
            clean = _clean(page.wikitext)
            bar.set_postfix(title=page.title[:12], new_rels=new_rels)
            try:
                raw     = self.backend.complete(PROMPT.format(title=page.title, text=clean[:2000]))
                triples = self._parse(raw)
            except Exception:
                continue
            for t in triples:
                subj = t.get("subject", "").strip()
                obj  = t.get("object",  "").strip()
                rel  = t.get("relation","").strip()
                conf = float(t.get("confidence", 0.0))
                if conf < self.min_confidence or not (subj and obj and rel):
                    continue
                kg.add_relation(Relation(
                    source=subj, target=obj, relation=rel,
                    confidence=conf, evidence=f"LLM@{page.title}",
                ))
                new_rels += 1

    @staticmethod
    def _parse(raw: str) -> list[dict]:
        try:
            m = re.search(r'\[.*\]', raw, re.DOTALL)
            if m:
                return json.loads(m.group())
        except Exception:
            pass
        return []
