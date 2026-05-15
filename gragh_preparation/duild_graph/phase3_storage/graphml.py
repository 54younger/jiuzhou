"""阶段3：GraphML导出（Gephi / Cytoscape 可视化）。"""
from __future__ import annotations
from pathlib import Path
from gragh_preparation.duild_graph.core.models import KnowledgeGraph
from gragh_preparation.duild_graph.core.interfaces import GraphStore


def _x(s: str) -> str:
    return s.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")


class GraphMLExporter(GraphStore):
    def __init__(self, output_path: str | Path = "output/kg.graphml") -> None:
        self.output_path = Path(output_path)

    def save(self, kg: KnowledgeGraph) -> None:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<graphml xmlns="http://graphml.graphdrawing.org/graphml">',
            '  <key id="label"    for="node" attr.name="label"    attr.type="string"/>',
            '  <key id="type"     for="node" attr.name="type"     attr.type="string"/>',
            '  <key id="relation" for="edge" attr.name="relation" attr.type="string"/>',
            '  <key id="conf"     for="edge" attr.name="conf"     attr.type="double"/>',
            '  <graph id="jiuzhou" edgedefault="directed">',
        ]
        for e in kg.entities.values():
            lines.append(f'    <node id="{_x(e.id)}">')
            lines.append(f'      <data key="label">{_x(e.label)}</data>')
            lines.append(f'      <data key="type">{_x(e.entity_type)}</data>')
            lines.append( '    </node>')

        for i, r in enumerate(kg.relations):
            lines.append(f'    <edge id="e{i}" source="{_x(r.source)}" target="{_x(r.target)}">')
            lines.append(f'      <data key="relation">{_x(r.relation)}</data>')
            lines.append(f'      <data key="conf">{r.confidence}</data>')
            lines.append( '    </edge>')

        lines += ['  </graph>', '</graphml>']
        self.output_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"✅ GraphML: {self.output_path}")

    def load(self) -> KnowledgeGraph:
        raise NotImplementedError("GraphML load 未实现，请使用 JsonGraphStore.load()")
