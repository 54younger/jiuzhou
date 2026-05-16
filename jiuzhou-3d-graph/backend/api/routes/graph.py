from fastapi import APIRouter
from .. import state

router = APIRouter()


@router.get("/graph")
def get_full_graph():
    return state.graph_cache
