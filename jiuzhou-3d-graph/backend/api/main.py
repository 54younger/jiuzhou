import pathlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .preprocessing import build_graph_data
from . import state
from .routes import graph, node, path, search

app = FastAPI(title="Jiuzhou Graph API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    print("Preprocessing graph data...")
    nodes, edges, metadata = build_graph_data()
    state.graph_cache["nodes"] = nodes
    state.graph_cache["edges"] = edges
    state.graph_cache["metadata"] = metadata
    print(f"Done. {len(nodes)} nodes, {len(edges)} edges")
    for ring, count in metadata["rings"].items():
        print(f"  {ring}: {count}")


# API routes — registered before the static-file catch-all so they take precedence.
app.include_router(graph.router, prefix="/api")
app.include_router(node.router, prefix="/api")
app.include_router(path.router, prefix="/api")
app.include_router(search.router, prefix="/api")

# Serve the frontend from the same origin.  Must come last so /api/* routes win.
_FRONTEND_DIR = pathlib.Path(__file__).parent.parent.parent / "frontend"
if _FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
