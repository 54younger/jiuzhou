"""Graph store backed by nodes.json + edges.json.

Node schema  : {id, label, entity_type, properties, sources}
Edge schema  : {source, target, relation, confidence, evidence}
entity_type  : "Person" | "Event"

Person properties (subset): categories, race, faction, era,
    title_honor, position, summary
Event properties  (subset): 来源, 人物 (list), 早于 (list), 晚于 (list),
    categories, event_time, description, references
"""

from __future__ import annotations

import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Optional


PERSON_RELATIONS = frozenset({
    "父子", "师徒", "挚友", "盟友", "敌对",
    "婚姻", "朋友", "君臣", "兄弟", "恋人",
    "师兄弟", "效忠", "BELONGS_TO",
})


class GraphStore:
    """In-memory graph loaded from JSON files."""

    def __init__(self, nodes: list[dict], edges: list[dict]) -> None:
        self._nodes: dict[str, dict] = {n["id"]: n for n in nodes}
        self._edges: list[dict] = edges

        self._out: dict[str, list[dict]] = defaultdict(list)
        self._in: dict[str, list[dict]] = defaultdict(list)
        for e in edges:
            src, tgt, rel = e["source"], e["target"], e["relation"]
            ev = e.get("evidence", "")
            self._out[src].append({"id": tgt, "relation": rel, "evidence": ev})
            self._in[tgt].append({"id": src, "relation": rel, "evidence": ev})

    # ── construction ──────────────────────────────────────────────────────────

    @classmethod
    def from_files(cls, nodes_path: Path | str, edges_path: Path | str) -> "GraphStore":
        with open(nodes_path, encoding="utf-8") as f:
            nodes = json.load(f)
        with open(edges_path, encoding="utf-8") as f:
            edges = json.load(f)
        return cls(nodes, edges)

    # ── node access ───────────────────────────────────────────────────────────

    def get_node(self, node_id: str) -> dict | None:
        return self._nodes.get(node_id)

    def get_person(self, person_id: str) -> dict | None:
        node = self._nodes.get(person_id)
        if node and node.get("entity_type") == "Person":
            return node
        return None

    def all_persons(self) -> list[dict]:
        return [n for n in self._nodes.values() if n.get("entity_type") == "Person"]

    # ── person relationships ───────────────────────────────────────────────────

    def get_person_neighbors(
        self,
        person_id: str,
        hops: int = 1,
        relations: Optional[list[str]] = None,
    ) -> dict:
        """Return subgraph of Person nodes reachable within *hops* via person relations."""
        allowed = set(relations) if relations else PERSON_RELATIONS
        visited: set[str] = set()
        frontier = {person_id}
        result_edges: list[dict] = []

        for _ in range(hops):
            next_frontier: set[str] = set()
            for nid in frontier:
                if nid in visited:
                    continue
                visited.add(nid)
                for nb in self._out.get(nid, []):
                    if nb["relation"] in allowed and self._nodes.get(nb["id"], {}).get("entity_type") == "Person":
                        result_edges.append({"source": nid, "target": nb["id"], "relation": nb["relation"], "evidence": nb["evidence"]})
                        if nb["id"] not in visited:
                            next_frontier.add(nb["id"])
                for nb in self._in.get(nid, []):
                    if nb["relation"] in allowed and self._nodes.get(nb["id"], {}).get("entity_type") == "Person":
                        result_edges.append({"source": nb["id"], "target": nid, "relation": nb["relation"], "evidence": nb["evidence"]})
                        if nb["id"] not in visited:
                            next_frontier.add(nb["id"])
            frontier = next_frontier

        result_nodes = [self._nodes[nid] for nid in visited if nid in self._nodes]
        return {"nodes": result_nodes, "edges": result_edges}

    # ── events ────────────────────────────────────────────────────────────────

    def get_person_events(self, person_id: str) -> list[dict]:
        """All Event nodes mentioning person_id, topologically sorted."""
        related: set[str] = set()

        # Method 1: event.properties.人物 contains person_id
        for node in self._nodes.values():
            if node.get("entity_type") != "Event":
                continue
            if person_id in node.get("properties", {}).get("人物", []):
                related.add(node["id"])

        # Method 2: 参与 edges from person to event
        for nb in self._out.get(person_id, []):
            if nb["relation"] == "参与":
                ev = self._nodes.get(nb["id"])
                if ev and ev.get("entity_type") == "Event":
                    related.add(nb["id"])

        events = [self._nodes[eid] for eid in related if eid in self._nodes]
        return _topo_sort_events(events)

    # ── verification ──────────────────────────────────────────────────────────

    def verify_relation(
        self,
        src: str,
        tgt: str,
        relation: Optional[str] = None,
    ) -> dict:
        """Check whether an edge (src→tgt or tgt→src) exists."""
        for e in self._edges:
            if e["source"] == src and e["target"] == tgt:
                if relation is None or e["relation"] == relation:
                    return {"exists": True, "relation": e["relation"], "evidence": e.get("evidence", ""), "reversed": False}
            if e["source"] == tgt and e["target"] == src:
                if relation is None or e["relation"] == relation:
                    return {"exists": True, "relation": e["relation"], "evidence": e.get("evidence", ""), "reversed": True}
        return {"exists": False, "relation": relation, "evidence": ""}

    # ── high-level biography material ─────────────────────────────────────────

    def get_biography_material(self, person_id: str) -> dict:
        """Assemble all graph material needed by Researcher Agent."""
        person = self.get_person(person_id)
        if person is None:
            raise ValueError(f"Person '{person_id}' not found in graph")

        subgraph = self.get_person_neighbors(person_id, hops=1)
        events = self.get_person_events(person_id)

        relations_by_type: dict[str, list[dict]] = defaultdict(list)
        for edge in subgraph["edges"]:
            other_id = edge["target"] if edge["source"] == person_id else edge["source"]
            other = self._nodes.get(other_id, {})
            relations_by_type[edge["relation"]].append({
                "id": other_id,
                "label": other.get("label", other_id),
                "summary": other.get("properties", {}).get("summary", ""),
                "evidence": edge.get("evidence", ""),
                "direction": "out" if edge["source"] == person_id else "in",
            })

        return {
            "person": person,
            "relations": dict(relations_by_type),
            "events": events,
            "neighbor_count": len(subgraph["nodes"]),
            "event_count": len(events),
            "sparse_profile": len(subgraph["nodes"]) < 3 and len(events) < 3,
        }


# ── helpers ───────────────────────────────────────────────────────────────────

def _topo_sort_events(events: list[dict]) -> list[dict]:
    """Kahn's algorithm on 早于/晚于 constraints within the event set."""
    id_set = {e["id"] for e in events}
    successors: dict[str, set[str]] = defaultdict(set)
    in_degree: dict[str, int] = {e["id"]: 0 for e in events}

    for ev in events:
        props = ev.get("properties", {})
        for later in props.get("早于", []):
            if later in id_set and later not in successors[ev["id"]]:
                successors[ev["id"]].add(later)
                in_degree[later] += 1
        for earlier in props.get("晚于", []):
            if earlier in id_set and ev["id"] not in successors[earlier]:
                successors[earlier].add(ev["id"])
                in_degree[ev["id"]] += 1

    queue: deque[str] = deque(eid for eid, deg in in_degree.items() if deg == 0)
    sorted_ids: list[str] = []
    while queue:
        eid = queue.popleft()
        sorted_ids.append(eid)
        for s in successors[eid]:
            in_degree[s] -= 1
            if in_degree[s] == 0:
                queue.append(s)

    id_to_event = {e["id"]: e for e in events}
    result = [id_to_event[eid] for eid in sorted_ids if eid in id_to_event]
    result.extend(e for e in events if e["id"] not in sorted_ids)
    return result
