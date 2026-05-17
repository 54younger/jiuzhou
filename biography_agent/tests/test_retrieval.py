"""Tests for retrieval layer (chunker, scene_index, style_index)."""

from __future__ import annotations

import pytest

from biography_agent.retrieval.chunker import chunk_book, extract_history_passages
from biography_agent.retrieval.scene_index import SceneIndex
from biography_agent.retrieval.style_index import StyleIndex
from biography_agent.config import BOOK_CHUNKS, STYLE_CORPUS


# ── Chunker ──────────────────────────────────────────────────────────────────

def test_chunker_produces_chunks(tmp_path, extractor):
    fake_book = tmp_path / "test.txt"
    fake_book.write_text(
        "<|chapter|>测试章节<|chapter|>\n"
        "吕归尘是青阳部的世子，他从小生活在北陆草原上。\n"
        "他的父亲是青阳大君，掌控着草原上最强大的部落。\n"
        "\n"
        "姬野来自离国，是一位年轻的王子，怀揣着天下的梦想。\n",
        encoding="utf-8",
    )
    chunks = chunk_book(fake_book, "test_vol", extractor)
    assert len(chunks) >= 1
    assert all("id" in c and "text" in c and "person_ids" in c for c in chunks)


def test_chunker_detects_history_style(tmp_path, extractor):
    fake_book = tmp_path / "test.txt"
    fake_book.write_text(
        "普通叙述段落，记叙日常生活与战争的场景，内容详实丰富。\n"
        "\n"
        "【历史】\n"
        "四十五年之后，大燮朝的官史《大燮河汉书》回头去描述这段乱世的时候是这么说的："
        "初，帝王失位，风云变作。强雄贵功业而贱人命，恃三尺剑，征诸天下。\n",
        encoding="utf-8",
    )
    chunks = chunk_book(fake_book, "test_vol", extractor)
    history = extract_history_passages(chunks)
    assert len(history) >= 1
    assert all(h["is_history_style"] for h in history)


def test_chunker_min_len_filter(tmp_path, extractor):
    fake_book = tmp_path / "test.txt"
    fake_book.write_text("短。\n\n很短。\n", encoding="utf-8")
    chunks = chunk_book(fake_book, "test_vol", extractor, min_len=40)
    assert all(len(c["text"]) >= 40 for c in chunks)


def test_chunker_person_ids(tmp_path, extractor):
    fake_book = tmp_path / "test.txt"
    fake_book.write_text(
        "吕归尘拔剑斩狼，救父于危难之中。姬野在远处眺望着战场的局势。\n",
        encoding="utf-8",
    )
    chunks = chunk_book(fake_book, "test_vol", extractor)
    if chunks:
        all_persons = [pid for c in chunks for pid in c["person_ids"]]
        assert "吕归尘" in all_persons


def test_chunker_section_hint(tmp_path, extractor):
    fake_book = tmp_path / "test.txt"
    fake_book.write_text(
        "<|chapter|>蛮族之主<|chapter|>\n"
        "青阳部的大君统治着广袤的北陆草原，其威权天下无双，万民臣服。\n",
        encoding="utf-8",
    )
    chunks = chunk_book(fake_book, "test_vol", extractor)
    if chunks:
        assert chunks[0]["section_hint"] == "蛮族之主"


# ── SceneIndex ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def scene_index():
    if not BOOK_CHUNKS.exists():
        pytest.skip("book_chunks.jsonl not found, run build_indexes.py first")
    return SceneIndex.from_jsonl(BOOK_CHUNKS)


def test_scene_index_loads(scene_index):
    assert len(scene_index._chunks) > 100


def test_scene_retrieve_returns_chunks(scene_index):
    results = scene_index.retrieve("吕归尘", k=3)
    assert len(results) <= 3
    assert all("text" in r for r in results)


def test_scene_retrieve_character_relevance(scene_index):
    results = scene_index.retrieve("吕归尘", k=5)
    assert all("吕归尘" in r["text"] or "吕归尘" in r.get("person_ids", []) for r in results)


def test_scene_retrieve_with_event_hint(scene_index):
    results = scene_index.retrieve("吕归尘", event_hint="救父杀狼", k=3)
    assert len(results) >= 1


def test_scene_retrieve_unknown_character(scene_index):
    results = scene_index.retrieve("不存在的人物xyz", k=3)
    assert results == []


# ── StyleIndex ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def style_index():
    style_path = STYLE_CORPUS / "piaomiao_history.jsonl"
    if not style_path.exists():
        pytest.skip("piaomiao_history.jsonl not found, run build_indexes.py first")
    return StyleIndex.from_jsonl(style_path)


def test_style_index_loads(style_index):
    assert len(style_index.all_shots()) >= 1


def test_style_all_shots_are_history(style_index):
    for shot in style_index.all_shots():
        assert shot["is_history_style"] is True


def test_style_retrieve_returns_shots(style_index):
    results = style_index.retrieve("起首", k=3)
    assert 1 <= len(results) <= 3
    assert all("text" in r for r in results)


def test_style_retrieve_evaluation_section(style_index):
    results = style_index.retrieve("评价", character="吕归尘", k=3)
    assert len(results) >= 1


def test_style_retrieve_character_boost(style_index):
    results_with = style_index.retrieve("评价", character="吕归尘", k=5)
    texts = [r["text"] for r in results_with]
    mentions = sum(1 for t in texts if "吕归尘" in t or "昭武公" in t)
    assert mentions >= 1
