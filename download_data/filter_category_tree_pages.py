"""Filter pages_content.json by titles collected from category_tree.json.

Usage:
  python filter_category_tree_pages.py
  python filter_category_tree_pages.py --tree data/category_tree.json --content data/pages_content.json --output data/pages_content_filtered.json

The script:
1. Reads category_tree.json
2. Collects every page title from all nodes' pages lists recursively
3. Filters pages_content.json entries whose title matches any collected page title
4. Writes the filtered result to a new JSON file
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any


DEFAULT_TREE_PATH = os.path.join("data", "category_tree.json")
DEFAULT_CONTENT_PATH = os.path.join("data", "pages_content.json")
DEFAULT_OUTPUT_PATH = os.path.join("data", "pages_content_filtered.json")


def load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path: str, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def iter_category_nodes(tree: Any):
    """Yield every category node from a tree structure.

    Supported shapes:
    - {"root_name": {"name": ..., "pages": [...], "subcats": [...]}, ...}
    - [{"name": ..., "pages": [...], "subcats": [...]} , ...]
    """
    if isinstance(tree, dict):
        for value in tree.values():
            if isinstance(value, dict):
                yield value
    elif isinstance(tree, list):
        for value in tree:
            if isinstance(value, dict):
                yield value


def collect_pages_from_node(node: dict[str, Any], collected: set[str]) -> None:
    for page in node.get("pages", []):
        if isinstance(page, str) and page:
            collected.add(page)

    for child in node.get("subcats", []):
        if isinstance(child, dict):
            collect_pages_from_node(child, collected)


def collect_pages_from_tree(tree: Any) -> set[str]:
    collected: set[str] = set()
    for node in iter_category_nodes(tree):
        collect_pages_from_node(node, collected)
    return collected


def filter_pages_content(pages_content: dict[str, Any], page_titles: set[str]) -> dict[str, Any]:
    filtered: dict[str, Any] = {}
    for page_id, payload in pages_content.items():
        if isinstance(payload, dict) and payload.get("title") in page_titles:
            filtered[str(page_id)] = payload
    return filtered


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Filter pages_content.json by pages collected from category_tree.json")
    parser.add_argument("--tree", default=DEFAULT_TREE_PATH, help=f"Path to category tree JSON (default: {DEFAULT_TREE_PATH})")
    parser.add_argument("--content", default=DEFAULT_CONTENT_PATH, help=f"Path to pages content JSON (default: {DEFAULT_CONTENT_PATH})")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_PATH, help=f"Path to output JSON (default: {DEFAULT_OUTPUT_PATH})")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    tree = load_json(args.tree)
    pages_content = load_json(args.content)

    page_titles = collect_pages_from_tree(tree)
    filtered = filter_pages_content(pages_content, page_titles)

    save_json(args.output, filtered)

    print(f"✅ 已读取分类树: {args.tree}")
    print(f"✅ 已读取页面内容: {args.content}")
    print(f"✅ 收集到页面标题数: {len(page_titles)}")
    print(f"✅ 匹配到内容条数: {len(filtered)}")
    print(f"✅ 已保存到: {args.output}")


if __name__ == "__main__":
    main()
