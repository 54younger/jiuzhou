"""阶段3：JSON文件存储（零依赖，可直接读取）。"""
from __future__ import annotations
import json
from dataclasses import asdict
from pathlib import Path
from gragh_preparation.duild_graph.core.models import Entity, Relation, KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import GraphStore


class JsonGraphStore(GraphStore):
    def __init__(self, output_dir: str | Path = "output") -> None:
        self.output_dir = Path(output_dir)

    def save(self, kg: KnowledgeGraph) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)

        nodes = [asdict(e) for e in kg.entities.values()]
        edges = [asdict(r) for r in kg.relations]

        nodes_path = self.output_dir / "nodes.json"
        edges_path = self.output_dir / "edges.json"

        nodes_path.write_text(json.dumps(nodes, ensure_ascii=False, indent=2), encoding="utf-8")
        edges_path.write_text(json.dumps(edges, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"✅ 节点: {nodes_path}  ({len(nodes)} 条)")
        print(f"✅ 边:   {edges_path}  ({len(edges)} 条)")

    def load(self) -> KnowledgeGraph:
        kg = KnowledgeGraph()
        nodes_path = self.output_dir / "nodes.json"
        edges_path = self.output_dir / "edges.json"

        if nodes_path.exists():
            for d in json.loads(nodes_path.read_text(encoding="utf-8")):
                kg.add_entity(Entity(**d))

        if edges_path.exists():
            for d in json.loads(edges_path.read_text(encoding="utf-8")):
                kg.add_relation(Relation(**d))

        return kg
