"""阶段3：Neo4j Cypher脚本导出。"""
from __future__ import annotations
from pathlib import Path
from gragh_preparation.duild_graph.core.models import KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import GraphStore


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


class Neo4jCypherExporter(GraphStore):
    def __init__(self, output_path: str | Path = "output/kg_neo4j.cypher") -> None:
        self.output_path = Path(output_path)

    def save(self, kg: KnowledgeGraph) -> None:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "// 九州知识图谱 Neo4j 导入脚本",
            "// 在 Neo4j Browser 中运行，或: cypher-shell < kg_neo4j.cypher",
            "",
            "CREATE INDEX IF NOT EXISTS FOR (n:Entity) ON (n.id);",
            "",
            "// 节点",
        ]
        for e in kg.entities.values():
            label   = _esc(e.label)
            etype   = e.entity_type
            summary = _esc(e.properties.get("summary", ""))
            lines.append(
                f"MERGE (n:Entity:{etype} {{id: '{_esc(e.id)}'}}) "
                f"SET n.label='{label}', n.summary='{summary}';"
            )

        lines.append("\n// 关系")
        for r in kg.relations:
            rel_type = r.relation.upper().replace(" ", "_").replace("_", "_")
            lines.append(
                f"MATCH (a:Entity {{id:'{_esc(r.source)}'}}), (b:Entity {{id:'{_esc(r.target)}'}}) "
                f"MERGE (a)-[:{rel_type} {{confidence:{r.confidence}}}]->(b);"
            )

        self.output_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"✅ Cypher: {self.output_path}")

    def load(self) -> KnowledgeGraph:
        raise NotImplementedError("Cypher load 未实现，请使用 JsonGraphStore.load()")
