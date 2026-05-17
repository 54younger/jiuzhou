"""
One-time script: preprocess graph data and export to frontend/data/graph.json.
Run from project root: python scripts/export_static.py
"""
import sys
import json
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')
os.environ.setdefault('JIUZHOU_DATA_DIR', os.path.abspath(DATA_DIR))

from backend.api.preprocessing import build_graph_data

nodes, edges, metadata = build_graph_data()
payload = {"nodes": nodes, "edges": edges, "metadata": metadata}

out_dir = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'data')
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, 'graph.json')

with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))

size_kb = os.path.getsize(out_path) / 1024
print(f"Exported {len(nodes)} nodes, {len(edges)} edges → {out_path} ({size_kb:.1f} KB)")
