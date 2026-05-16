"""阶段3：Neo4j Cypher脚本导出。"""
from __future__ import annotations
from pathlib import Path
from gragh_preparation.duild_graph.core.models import KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import GraphStore


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def _str_list(items: list[str]) -> str:
    """将字符串列表序列化为 Cypher 数组字面量，如 ['a', 'b']。"""
    return "[" + ", ".join(f"'{_esc(v)}'" for v in items) + "]"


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
            props = e.properties
            sets: list[str] = [
                f"n.label='{_esc(e.label)}'",
                f"n.summary='{_esc(props.get('summary', ''))}'",
            ]

            categories = props.get("categories", [])
            if categories:
                sets.append(f"n.categories={_str_list(categories)}")

            if e.sources:
                sets.append(f"n.sources={_str_list(e.sources)}")

            for key in ("era", "title_honor", "position"):
                val = props.get(key)
                if val:
                    sets.append(f"n.{key}='{_esc(val)}'")

            lines.append(
                f"MERGE (n:Entity:{e.entity_type} {{id: '{_esc(e.id)}'}}) "
                f"SET {', '.join(sets)};"
            )

        lines.append("\n// 关系")
        for r in kg.relations:
            rel_type = r.relation.upper().replace(" ", "_")
            rel_props: list[str] = [
                f"relation: '{_esc(r.relation)}'",
                f"confidence: {r.confidence}",
            ]
            if r.evidence:
                rel_props.append(f"evidence: '{_esc(r.evidence)}'")
            lines.append(
                f"MATCH (a:Entity {{id:'{_esc(r.source)}'}}), (b:Entity {{id:'{_esc(r.target)}'}}) "
                f"MERGE (a)-[:{rel_type} {{{', '.join(rel_props)}}}]->(b);"
            )

        self.output_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"✅ Cypher: {self.output_path}")

    def load(self) -> KnowledgeGraph:
        raise NotImplementedError("Cypher load 未实现，请使用 JsonGraphStore.load()")
