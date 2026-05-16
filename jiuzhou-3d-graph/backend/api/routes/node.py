from fastapi import APIRouter, HTTPException
from .. import state

router = APIRouter()


@router.get("/node/{node_id}")
def get_node(node_id: str):
    data = state.graph_cache
    node_map = {n["id"]: n for n in data["nodes"]}

    if node_id not in node_map:
        raise HTTPException(status_code=404, detail="Node not found")

    center = node_map[node_id]

    connected_edges = [
        e for e in data["edges"]
        if e["source"] == node_id or e["target"] == node_id
    ]

    neighbor_ids = set()
    for e in connected_edges:
        if e["source"] == node_id:
            neighbor_ids.add(e["target"])
        else:
            neighbor_ids.add(e["source"])

    neighbors = [node_map[nid] for nid in neighbor_ids if nid in node_map]

    return {
        "center": center,
        "neighbors": neighbors,
        "edges": connected_edges,
    }
