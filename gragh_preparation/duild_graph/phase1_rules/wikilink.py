"""阶段1：内链关系抽取器

扫描 wikitext 中的 [[链接]]，结合上下文模式匹配：
- 父子、师徒、婚姻等有名关系（confidence=1.0）
- 共现关系（可选，confidence=0.5）
"""
from __future__ import annotations

import re

from gragh_preparation.duild_graph.core.models import WikiPage, Relation, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor

_WIKILINK_RE = re.compile(r'\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]')

# (pattern, relation, confidence)
# 模式中用 {T} 替代 re.escape(target)
_PATTERNS: list[tuple[str, str, float]] = [
    # 父系
    (r'是\[\[{T}\]\]的(?:小|长|次|幺|独)?(?:女儿|儿子|子女|孩子|嗣子)', '父子', 1.0),
    (r'\[\[{T}\]\]的(?:小|长|次|幺|独)?(?:女儿|儿子|子女)',             '父子', 1.0),
    (r'(?:他|她|其)的父(?:亲|王|皇)(?:是|为)?\s*\[\[{T}\]\]',          '父子', 1.0),
    (r'父(?:亲|王|皇)(?:是|为)?\s*\[\[{T}\]\]',                        '父子', 1.0),
    # 师徒
    (r'\[\[{T}\]\]是?\s*(?:他|她|其)的?师(?:父|傅)',                    '师徒', 1.0),
    (r'拜?\s*\[\[{T}\]\]\s*为师',                                       '师徒', 0.9),
    (r'(?:他|她|其)的?师(?:父|傅)(?:是|为)?\s*\[\[{T}\]\]',            '师徒', 1.0),
    # 婚姻
    (r'成为\[\[{T}\]\]的妻子',                                          '婚姻', 1.0),
    (r'成为\[\[{T}\]\]的丈夫',                                          '婚姻', 1.0),
    (r'\[\[{T}\]\]的妻子',                                              '婚姻', 1.0),
    (r'\[\[{T}\]\]的丈夫',                                              '婚姻', 1.0),
    # 君臣
    (r'效忠(?:于)?\[\[{T}\]\]',                                        '君臣', 0.9),
    (r'(?:他|她)的主君(?:是|为)?\s*\[\[{T}\]\]',                       '君臣', 1.0),
]


def _build_compiled(target: str) -> list[tuple[re.Pattern, str, float]]:
    t = re.escape(target)
    return [(re.compile(p.replace('{T}', t)), rel, conf)
            for p, rel, conf in _PATTERNS]


class WikilinkExtractor(Extractor):
    """从 wikitext 内链上下文中抽取有名关系；可选输出共现边。"""

    def __init__(
        self,
        include_cooccurrence: bool = False,
        min_confidence: float = 0.0,
    ) -> None:
        self.include_cooccurrence = include_cooccurrence
        self.min_confidence = min_confidence

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        titles = {p.title for p in pages}

        for page in pages:
            wikitext = page.wikitext
            matched_targets: set[str] = set()

            for m in _WIKILINK_RE.finditer(wikitext):
                target = m.group(1).strip()
                if target == page.title or target not in titles:
                    continue

                compiled = _build_compiled(target)
                found = False
                for pat, rel, conf in compiled:
                    if conf < self.min_confidence:
                        continue
                    if pat.search(wikitext):
                        kg.add_relation(Relation(
                            source=page.title,
                            target=target,
                            relation=rel,
                            confidence=conf,
                            evidence=self._snippet(wikitext, target),
                        ))
                        matched_targets.add(target)
                        found = True
                        break

                if not found and self.include_cooccurrence and target not in matched_targets:
                    if 0.5 >= self.min_confidence:
                        kg.add_relation(Relation(
                            source=page.title,
                            target=target,
                            relation='共现',
                            confidence=0.5,
                        ))
                        matched_targets.add(target)

    @staticmethod
    def _snippet(text: str, target: str, window: int = 40) -> str:
        idx = text.find(f'[[{target}]]')
        if idx == -1:
            return ''
        start = max(0, idx - window)
        end   = min(len(text), idx + len(target) + 4 + window)
        return text[start:end].replace('\n', ' ')
