from fastapi import APIRouter
from .. import state

router = APIRouter()


@router.get("/search")
def search_nodes(q: str = "", limit: int = 20):
    data = state.graph_cache
    if not q:
        return []
    q_lower = q.lower()
    results = [
        {"id": n["id"], "label": n["label"], "type": n["type"]}
        for n in data["nodes"]
        if q_lower in n["label"].lower()
    ]
    return results[:limit]
