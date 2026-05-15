"""阶段2：LLM关系三元组抽取器，多线程并行 + 断点恢复"""
from __future__ import annotations
import json, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
from gragh_preparation.duild_graph.core.models import WikiPage, Relation, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor, LLMBackend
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
- confidence: 置信度（1.0=明确陈述 0.8=强暗示 0.6=合理推断）

只返回JSON数组，不要解释。"""


def _clean(wikitext: str) -> str:
    text = _CLEAN_RES[0].sub("", wikitext)
    text = _CLEAN_RES[1].sub("", text)
    return _CLEAN_RES[2].sub(r"\1", text).strip()


class LLMRelationExtractor(Extractor):
    """
    多线程并行关系抽取器（每条词条独立 prompt，保持准确率）。

    workers    : 并行线程数，对应同时发起的 Ollama 请求数
    checkpoint : 断点文件路径；重启后自动跳过已处理词条
    """

    def __init__(
        self,
        backend:        LLMBackend,
        workers:        int   = 4,
        min_chars:      int   = 200,
        min_confidence: float = 0.6,
        checkpoint:     str | Path | None = "output/ckpt_relations.json",
    ) -> None:
        self.backend        = backend
        self.workers        = workers
        self.min_chars      = min_chars
        self.min_confidence = min_confidence
        self.checkpoint     = Path(checkpoint) if checkpoint else None

    # ── 断点 I/O ──────────────────────────────────────────────────
    def _load_checkpoint(self) -> tuple[set[str], list[dict]]:
        if self.checkpoint and self.checkpoint.exists():
            data = json.loads(self.checkpoint.read_text(encoding="utf-8"))
            return set(data.get("done", [])), data.get("relations", [])
        return set(), []

    def _save_checkpoint(self, done: set[str], relations: list[dict]) -> None:
        if self.checkpoint is None:
            return
        self.checkpoint.parent.mkdir(parents=True, exist_ok=True)
        self.checkpoint.write_text(
            json.dumps({"done": sorted(done), "relations": relations},
                       ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ── 单页处理（在工作线程中调用）──────────────────────────────
    def _process_one(self, page: WikiPage) -> list[Relation]:
        clean = _clean(page.wikitext)
        raw   = self.backend.complete(
            PROMPT.format(title=page.title, text=clean[:2000])
        )
        results: list[Relation] = []
        for t in self._parse(raw):
            subj = t.get("subject", "").strip()
            obj  = t.get("object",  "").strip()
            rel  = t.get("relation","").strip()
            conf = float(t.get("confidence", 0.0))
            if conf >= self.min_confidence and subj and obj and rel:
                results.append(Relation(
                    source=subj, target=obj, relation=rel,
                    confidence=conf, evidence=f"LLM@{page.title}",
                ))
        return results

    # ── 主流程 ────────────────────────────────────────────────────
    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        done, saved_rels = self._load_checkpoint()

        # 恢复已保存的关系
        for r in saved_rels:
            kg.add_relation(Relation(**r))

        candidates = [
            p for p in pages
            if p.title not in done and len(_clean(p.wikitext)) >= self.min_chars
        ]

        bar = tqdm(total=len(candidates), desc="2-a 关系抽取",
                   unit="词条", initial=0)
        bar.set_postfix(done=len(done), rels=len(saved_rels))

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {pool.submit(self._process_one, p): p for p in candidates}
            for fut in as_completed(futures):
                page = futures[fut]
                try:
                    new_rels = fut.result()
                except Exception:
                    new_rels = []

                for r in new_rels:
                    kg.add_relation(r)
                    saved_rels.append(asdict(r))

                done.add(page.title)
                self._save_checkpoint(done, saved_rels)
                bar.update(1)
                bar.set_postfix(done=len(done), rels=len(saved_rels))

        bar.close()

    @staticmethod
    def _parse(raw: str) -> list[dict]:
        try:
            m = re.search(r'\[.*\]', raw, re.DOTALL)
            if m:
                return json.loads(m.group())
        except Exception:
            pass
        return []
