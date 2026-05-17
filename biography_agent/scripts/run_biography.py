#!/usr/bin/env python3
"""Generate a 九州缥缈录 character biography.

Usage:
    cd biography_agent/
    DEEPSEEK_API_KEY=sk-xxx python scripts/run_biography.py 吕归尘
    python scripts/run_biography.py 吕归尘 --max-revisions 2 --no-verbose
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from biography_agent.config import NODES_PATH, EDGES_PATH, BOOK_CHUNKS, STYLE_CORPUS
from biography_agent.tools.graph import GraphStore
from biography_agent.tools.ner import EntityExtractor
from biography_agent.retrieval.scene_index import SceneIndex
from biography_agent.retrieval.style_index import StyleIndex
from biography_agent.agents.researcher import ResearcherAgent
from biography_agent.agents.planner import PlannerAgent
from biography_agent.agents.writer import WriterAgent
from biography_agent.agents.critic import CriticAgent
from biography_agent.llm.deepseek import DeepSeekClient
from biography_agent.orchestration.pipeline import BiographyPipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a 九州 character biography")
    parser.add_argument("character", help="Character name, e.g. 吕归尘")
    parser.add_argument("--max-revisions", type=int, default=2)
    parser.add_argument("--no-verbose", action="store_true")
    args = parser.parse_args()

    verbose = not args.no_verbose

    if not BOOK_CHUNKS.exists():
        print("ERROR: book_chunks.jsonl not found. Run: python scripts/build_indexes.py")
        sys.exit(1)

    style_path = STYLE_CORPUS / "piaomiao_history.jsonl"
    if not style_path.exists():
        print("ERROR: piaomiao_history.jsonl not found. Run: python scripts/build_indexes.py")
        sys.exit(1)

    if verbose:
        print("Loading graph...")
    graph = GraphStore.from_files(NODES_PATH, EDGES_PATH)
    extractor = EntityExtractor.from_graph(graph)  # noqa: F841 — used implicitly by NER

    if verbose:
        print("Loading indexes...")
    scene_index = SceneIndex.from_jsonl(BOOK_CHUNKS)
    style_index = StyleIndex.from_jsonl(style_path)

    llm = DeepSeekClient()

    pipeline = BiographyPipeline(
        researcher=ResearcherAgent(graph, scene_index, style_index),
        planner=PlannerAgent(llm),
        writer=WriterAgent(llm, scene_index, style_index),
        critic=CriticAgent(llm, graph),
        max_revisions=args.max_revisions,
        verbose=verbose,
    )

    bb = pipeline.run(args.character)
    md_path, json_path = bb.save()

    print(f"\n{'='*50}")
    print(f"Biography saved to: {md_path}")
    print(f"Report saved to:    {json_path}")
    report = bb.report()
    print(f"Tokens used:        {report['total_tokens']}")
    print(f"Revisions:          {report['revision_counts']}")
    print(f"Hallucination flags:{report['hallucination_flags']}")
    print(f"Style warnings:     {report['style_warnings']}")


if __name__ == "__main__":
    main()
