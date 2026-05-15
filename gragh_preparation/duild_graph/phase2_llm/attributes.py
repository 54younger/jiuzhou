"""阶段2：LLM实体属性补全器，多线程并行 + 断点恢复"""
from __future__ import annotations
import json, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from gragh_preparation.duild_graph.core.models import WikiPage, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import Extractor, LLMBackend
from tqdm.auto import tqdm

_CLEAN_RES = [
    re.compile(r'<ref[^>]*>.*?</ref>', re.DOTALL),
    re.compile(r'\{\{[^}]+\}\}'),
    re.compile(r'\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]'),
]

PROMPT = (
    "从以下九州 wiki 词条中提取结构化属性。\n\n"
    "词条标题：{title}\n词条内容：{text}\n\n"
    "以 JSON 格式返回（不确定则留空字符串）：\n"
    '{{"race":"种族","faction":"阵营","era":"时代",'
    '"title_honor":"封号","position":"职位","summary":"一句话简介(≤50字)"}}\n\n'
    "只返回JSON。"
)

FIELDS = ("race", "faction", "era", "title_honor", "position", "summary")


def _clean(wikitext: str) -> str:
    text = _CLEAN_RES[0].sub("", wikitext)
    text = _CLEAN_RES[1].sub("", text)
    return _CLEAN_RES[2].sub(r"\1", text).strip()


class LLMAttributeEnricher(Extractor):
    """
    多线程并行属性补全器（每个人物独立 prompt）。

    workers    : 并行线程数
    checkpoint : 断点文件路径
    """

    def __init__(
        self,
        backend:    LLMBackend,
        workers:    int   = 4,
        min_chars:  int   = 50,
        checkpoint: str | Path | None = "output/ckpt_attributes.json",
    ) -> None:
        self.backend    = backend
        self.workers    = workers
        self.min_chars  = min_chars
        self.checkpoint = Path(checkpoint) if checkpoint else None

    def _load_checkpoint(self) -> tuple[set[str], dict[str, dict]]:
        if self.checkpoint and self.checkpoint.exists():
            data = json.loads(self.checkpoint.read_text(encoding="utf-8"))
            return set(data.get("done", [])), data.get("properties", {})
        return set(), {}

    def _save_checkpoint(self, done: set[str], properties: dict[str, dict]) -> None:
        if self.checkpoint is None:
            return
        self.checkpoint.parent.mkdir(parents=True, exist_ok=True)
        self.checkpoint.write_text(
            json.dumps({"done": sorted(done), "properties": properties},
                       ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _process_one(self, title: str, wikitext: str) -> dict:
        clean = _clean(wikitext)
        raw   = self.backend.complete(PROMPT.format(title=title, text=clean[:1500]))
        try:
            m = re.search(r'\{.*\}', raw, re.DOTALL)
            if m:
                return json.loads(m.group())
        except Exception:
            pass
        return {}

    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None:
        done, saved_props = self._load_checkpoint()
        page_map = {p.title: p for p in pages}

        # 恢复已保存的属性到当前 kg
        for title, props in saved_props.items():
            if title in kg.entities:
                for field, val in props.items():
                    if val:
                        kg.entities[title].properties[field] = val

        persons = [
            (title, entity)
            for title, entity in kg.entities.items()
            if entity.entity_type == "Person"
            and title in page_map
            and title not in done
            and len(_clean(page_map[title].wikitext)) >= self.min_chars
        ]

        bar = tqdm(total=len(persons), desc="2-b 属性补全",
                   unit="人物", initial=len(done))
        bar.set_postfix(enriched=len(saved_props))
        enriched = len(saved_props)

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {
                pool.submit(self._process_one, title, page_map[title].wikitext): (title, entity)
                for title, entity in persons
            }
            for fut in as_completed(futures):
                title, entity = futures[fut]
                try:
                    data = fut.result()
                except Exception:
                    data = {}

                props: dict[str, str] = {}
                for field in FIELDS:
                    val = data.get(field, "").strip()
                    if val:
                        entity.properties[field] = val
                        props[field] = val
                if props:
                    saved_props[title] = props
                    enriched += 1

                done.add(title)
                self._save_checkpoint(done, saved_props)
                bar.update(1)
                bar.set_postfix(enriched=enriched)

        bar.close()
