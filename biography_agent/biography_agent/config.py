from pathlib import Path

ROOT = Path(__file__).parent.parent

DATA_ROOT = ROOT.parent / "gragh_preparation" / "duild_graph" / "output" / "full"
NODES_PATH = DATA_ROOT / "nodes.json"
EDGES_PATH = DATA_ROOT / "edges.json"

BOOKS_DIR = ROOT.parent / "books"

LOCAL_DATA = ROOT / "data"
INDEXES_DIR = LOCAL_DATA / "indexes"
STYLE_CORPUS = LOCAL_DATA / "style_corpus"
BOOK_CHUNKS = LOCAL_DATA / "book_chunks.jsonl"
OUTPUT_DIR = ROOT / "output"

for _d in (LOCAL_DATA, INDEXES_DIR, STYLE_CORPUS, OUTPUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)
