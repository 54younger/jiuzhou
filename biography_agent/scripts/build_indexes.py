#!/usr/bin/env python3
"""Build BM25 scene index and style corpus JSONL files from 缥缈录 books.

Usage:
    cd biography_agent/
    python scripts/build_indexes.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from biography_agent.config import BOOK_CHUNKS, BOOKS_DIR, NODES_PATH, EDGES_PATH, STYLE_CORPUS
from biography_agent.retrieval.chunker import chunk_book, extract_history_passages
from biography_agent.tools.graph import GraphStore
from biography_agent.tools.ner import EntityExtractor

STYLE_OUT = STYLE_CORPUS / "piaomiao_history.jsonl"

VOL_NAMES = {
    "九州_缥缈录ⅰ_蛮荒.txt": "vol1",
    "九州_缥缈录ⅱ_苍云古齿.txt": "vol2",
    "九州_缥缈录ⅲ_天下名将.txt": "vol3",
    "九州_缥缈录ⅳ_辰月之征.txt": "vol4",
    "九州_缥缈录ⅴ_一生之盟.txt": "vol5",
    "九州_缥缈录ⅵ_豹魂.txt": "vol6",
}


def main() -> None:
    print("Loading graph and building NER extractor...")
    store = GraphStore.from_files(NODES_PATH, EDGES_PATH)
    extractor = EntityExtractor.from_graph(store)

    all_chunks: list[dict] = []
    all_history: list[dict] = []

    for filename, vol_name in VOL_NAMES.items():
        path = BOOKS_DIR / filename
        if not path.exists():
            print(f"  SKIP (not found): {filename}")
            continue
        print(f"  Chunking {filename} ({vol_name})...")
        chunks = chunk_book(path, vol_name, extractor)
        history = extract_history_passages(chunks)
        print(f"    {len(chunks)} chunks, {len(history)} history-style")
        all_chunks.extend(chunks)
        all_history.extend(history)

    print(f"\nTotal: {len(all_chunks)} scene chunks, {len(all_history)} style shots")

    print(f"Writing {BOOK_CHUNKS}...")
    with BOOK_CHUNKS.open("w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"Writing {STYLE_OUT}...")
    with STYLE_OUT.open("w", encoding="utf-8") as f:
        for shot in all_history:
            f.write(json.dumps(shot, ensure_ascii=False) + "\n")

    print("Done.")


if __name__ == "__main__":
    main()
