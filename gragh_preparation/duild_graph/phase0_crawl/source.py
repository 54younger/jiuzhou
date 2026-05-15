"""阶段0：从 pages_content_filtered_cleaned.json 加载 WikiPage 对象。"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Iterator
from gragh_preparation.duild_graph.core.models import WikiPage
from gragh_preparation.duild_graph.core.interfaces import PageSource

DEFAULT_PATH = Path(__file__).parent.parent / "data" / "pages_content_filtered_cleaned.json"


class FilePageSource(PageSource):
    """读取本地 JSON 文件，生成 WikiPage 流。"""

    def __init__(self, path: str | Path = DEFAULT_PATH) -> None:
        self.path = Path(path)

    def pages(self) -> Iterator[WikiPage]:
        data: dict = json.loads(self.path.read_text(encoding="utf-8"))
        for page_id, payload in data.items():
            if not isinstance(payload, dict):
                continue
            yield WikiPage(
                page_id=int(page_id),
                title=payload.get("title", ""),
                wikitext=payload.get("wikitext", ""),
                namespace=payload.get("namespace", 0),
            )

    def load_all(self) -> list[WikiPage]:
        return list(self.pages())
