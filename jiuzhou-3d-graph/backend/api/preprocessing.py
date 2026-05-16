import json
import os
import math
import random

import numpy as np
import networkx as nx

from .normalizers import RACE_MAP, get_edge_category

def _default_data_dir() -> str:
    return os.path.join(
        os.path.dirname(__file__), "..", "..", "..",
        "gragh_preparation", "duild_graph", "output", "full"
    )


def get_data_dir() -> str:
    return os.environ.get("JIUZHOU_DATA_DIR") or _default_data_dir()


def load_raw_data():
    data_dir = get_data_dir()
    with open(os.path.join(data_dir, "nodes.json"), encoding="utf-8") as f:
        raw_nodes = json.load(f)
    with open(os.path.join(data_dir, "edges.json"), encoding="utf-8") as f:
        raw_edges = json.load(f)
    return raw_nodes, raw_edges


def extract_works(sources_list):
    """Extract work names from sources like ['作品:缥缈录-苍云古齿'] -> ['缥缈录']"""
    works = set()
    for s in sources_list:
        if "作品:" in s:
            work = s.replace("作品:", "").split("-")[0].split("·")[0].strip()
            works.add(work)
    return list(works)


def normalize_race(race_str):
    return RACE_MAP.get(race_str, race_str) if race_str else None


def compute_rings(raw_nodes, raw_edges):
    """Compute ring assignment: core / middle / outer / ambient"""
    G = nx.Graph()
    for n in raw_nodes:
        G.add_node(n["id"])
    for e in raw_edges:
        G.add_edge(e["source"], e["target"])

    # Core: nodes where 来源 contains 缥缈录
    core_ids = set()
    for n in raw_nodes:
        sources = n.get("properties", {}).get("来源", [])
        works = extract_works(sources)
        if "缥缈录" in works:
            core_ids.add(n["id"])

    # Middle: neighbours of core (not in core)
    middle_ids = set()
    for nid in core_ids:
        if nid in G:
            for nb in G.neighbors(nid):
                if nb not in core_ids:
                    middle_ids.add(nb)

    # Component sizes
    components = list(nx.connected_components(G))
    node_to_comp_size = {}
    for comp in components:
        for nid in comp:
            node_to_comp_size[nid] = len(comp)

    rings = {}
    for n in raw_nodes:
        nid = n["id"]
        comp_size = node_to_comp_size.get(nid, 1)
        if nid in core_ids:
            rings[nid] = "core"
        elif nid in middle_ids:
            rings[nid] = "middle"
        elif comp_size >= 3:
            rings[nid] = "outer"
        else:
            rings[nid] = "ambient"

    return rings


def compute_3d_layout(raw_nodes, raw_edges, rings):
    """
    Layered spring layout:
      core:    R=40
      middle:  R=80
      outer:   R=150
      ambient: R=220
    Nodes are constrained to shells; spring forces act only between
    nodes in the same or adjacent rings.
    """
    RING_RADII = {"core": 40, "middle": 80, "outer": 150, "ambient": 220}

    node_ids = [n["id"] for n in raw_nodes]
    node_index = {nid: i for i, nid in enumerate(node_ids)}
    N = len(node_ids)

    pos = np.zeros((N, 3))
    rng = random.Random(42)

    for n in raw_nodes:
        nid = n["id"]
        i = node_index[nid]
        ring = rings.get(nid, "ambient")
        r = RING_RADII[ring]
        phi = math.acos(2 * rng.random() - 1)
        theta = 2 * math.pi * rng.random()
        pos[i] = [
            r * math.sin(phi) * math.cos(theta),
            r * math.sin(phi) * math.sin(theta),
            r * math.cos(phi),
        ]

    ring_order = {"core": 0, "middle": 1, "outer": 2, "ambient": 3}
    iterations = 150
    dt = 0.3

    for _ in range(iterations):
        forces = np.zeros((N, 3))

        for e in raw_edges:
            s, t = e["source"], e["target"]
            if s not in node_index or t not in node_index:
                continue
            si, ti = node_index[s], node_index[t]
            ring_s = rings.get(s, "ambient")
            ring_t = rings.get(t, "ambient")
            if abs(ring_order[ring_s] - ring_order[ring_t]) <= 1:
                delta = pos[ti] - pos[si]
                dist = np.linalg.norm(delta) + 1e-8
                r_s = RING_RADII[ring_s]
                r_t = RING_RADII[ring_t]
                rest = (r_t - r_s) * 0.5 + 8 if ring_s != ring_t else 12
                force_mag = (dist - rest) * 0.05
                f = force_mag * delta / dist
                forces[si] += f
                forces[ti] -= f

        for n in raw_nodes:
            nid = n["id"]
            i = node_index[nid]
            ring = rings.get(nid, "ambient")
            target_r = RING_RADII[ring]
            cur_r = np.linalg.norm(pos[i]) + 1e-8
            radial_force = (target_r - cur_r) * 0.3
            pos[i] += forces[i] * dt + (pos[i] / cur_r) * radial_force
            new_r = np.linalg.norm(pos[i]) + 1e-8
            clamp_r = max(target_r * 0.7, min(target_r * 1.3, new_r))
            pos[i] = pos[i] / new_r * clamp_r

    return {node_ids[i]: pos[i].tolist() for i in range(N)}


def build_graph_data():
    """Main preprocessing: returns (processed_nodes, processed_edges, metadata)."""
    raw_nodes, raw_edges = load_raw_data()
    rings = compute_rings(raw_nodes, raw_edges)
    layout = compute_3d_layout(raw_nodes, raw_edges, rings)

    # Degree map
    degree: dict = {}
    for e in raw_edges:
        degree[e["source"]] = degree.get(e["source"], 0) + 1
        degree[e["target"]] = degree.get(e["target"], 0) + 1

    processed_nodes = []
    all_race_categories: set = set()
    all_works: set = set()

    for n in raw_nodes:
        nid = n["id"]
        props = n.get("properties", {})

        raw_sources = props.get("来源", [])
        works = extract_works(raw_sources)
        for w in works:
            all_works.add(w)

        raw_race = props.get("race", "")
        normalized_race = normalize_race(raw_race)

        categories = props.get("categories", [])
        race_category = categories[0] if categories else None
        if race_category:
            all_race_categories.add(race_category)

        ring = rings.get(nid, "ambient")
        pos = layout.get(nid, [0.0, 0.0, 0.0])

        processed_nodes.append(
            {
                "id": nid,
                "label": n.get("label", nid),
                "type": n.get("entity_type", "Event"),
                "race": normalized_race,
                "race_category": race_category,
                "categories": categories,
                "era": props.get("era", ""),
                "faction": props.get("faction", ""),
                "summary": props.get("summary", ""),
                "description": props.get("description", props.get("详细描述", "")),
                "works": works,
                "in_piaomiao": ring == "core",
                "in_piaomiao_neighbor": ring == "middle",
                "degree": degree.get(nid, 0),
                "ring": ring,
                "x": round(pos[0], 3),
                "y": round(pos[1], 3),
                "z": round(pos[2], 3),
            }
        )

    processed_edges = []
    for e in raw_edges:
        relation = e.get("relation", "")
        cat = get_edge_category(relation)
        processed_edges.append(
            {
                "source": e["source"],
                "target": e["target"],
                "relation": relation,
                "category": cat,
                "confidence": e.get("confidence", 1.0),
            }
        )

    ring_counts = {"core": 0, "middle": 0, "outer": 0, "ambient": 0}
    for n in processed_nodes:
        ring_counts[n["ring"]] += 1

    metadata = {
        "rings": ring_counts,
        "race_categories": sorted(list(all_race_categories)),
        "works": sorted(list(all_works)),
    }

    return processed_nodes, processed_edges, metadata
