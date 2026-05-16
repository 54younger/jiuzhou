from fastapi import APIRouter
import networkx as nx
from .. import state

router = APIRouter()


@router.get("/path")
def get_path(source: str, target: str, max_hops: int = 5):
    data = state.graph_cache
    node_map = {n["id"]: n for n in data["nodes"]}

    G = nx.Graph()
    for n in data["nodes"]:
        G.add_node(n["id"])
    for e in data["edges"]:
        G.add_edge(e["source"], e["target"], **e)

    try:
        path_nodes = nx.shortest_path(G, source, target)
        if len(path_nodes) - 1 > max_hops:
            return {"found": False, "nodes": [], "edges": []}

        path_edges = []
        for i in range(len(path_nodes) - 1):
            s, t = path_nodes[i], path_nodes[i + 1]
            for e in data["edges"]:
                if (e["source"] == s and e["target"] == t) or \
                   (e["source"] == t and e["target"] == s):
                    path_edges.append(e)
                    break

        return {
            "found": True,
            "nodes": [node_map[nid] for nid in path_nodes if nid in node_map],
            "edges": path_edges,
        }
    except nx.NetworkXNoPath:
        return {"found": False, "nodes": [], "edges": []}
    except nx.NodeNotFound:
        return {"found": False, "nodes": [], "edges": []}
