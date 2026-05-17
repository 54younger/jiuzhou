"""Tests for ResearcherAgent and PlannerAgent."""

from __future__ import annotations

import pytest

from biography_agent.agents.researcher import ResearcherAgent
from biography_agent.agents.planner import PlannerAgent, _summarize_case_file
from biography_agent.config import BOOK_CHUNKS, STYLE_CORPUS


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def scene_index():
    from biography_agent.retrieval.scene_index import SceneIndex
    if not BOOK_CHUNKS.exists():
        pytest.skip("book_chunks.jsonl not found, run build_indexes.py first")
    return SceneIndex.from_jsonl(BOOK_CHUNKS)


@pytest.fixture(scope="module")
def style_index():
    from biography_agent.retrieval.style_index import StyleIndex
    style_path = STYLE_CORPUS / "piaomiao_history.jsonl"
    if not style_path.exists():
        pytest.skip("piaomiao_history.jsonl not found, run build_indexes.py first")
    return StyleIndex.from_jsonl(style_path)


@pytest.fixture(scope="module")
def researcher(graph, scene_index, style_index):
    return ResearcherAgent(graph, scene_index, style_index)


@pytest.fixture(scope="module")
def case_file(researcher):
    return researcher.research("吕归尘")


# ── ResearcherAgent ───────────────────────────────────────────────────────────

def test_researcher_returns_case_file(case_file):
    assert case_file["character"] == "吕归尘"
    assert "person" in case_file
    assert "events" in case_file
    assert "relations" in case_file
    assert "scene_excerpts" in case_file
    assert "style_shots" in case_file


def test_researcher_person_node(case_file):
    person = case_file["person"]
    assert person["entity_type"] == "Person"
    assert person["properties"]["faction"] == "青阳部"


def test_researcher_events_nonempty(case_file):
    assert case_file["event_count"] >= 5
    assert len(case_file["events"]) >= 5


def test_researcher_events_are_event_nodes(case_file):
    for evt in case_file["events"]:
        assert evt["entity_type"] == "Event"


def test_researcher_scene_excerpts(case_file):
    assert len(case_file["scene_excerpts"]) >= 1
    for chunk in case_file["scene_excerpts"]:
        assert "text" in chunk
        assert "吕归尘" in chunk.get("person_ids", []) or "吕归尘" in chunk["text"]


def test_researcher_style_shots_all_sections(case_file):
    shots = case_file["style_shots"]
    for section in ["起首", "家世", "生平", "评价"]:
        assert section in shots


def test_researcher_style_shots_are_history_style(case_file):
    for section, shots in case_file["style_shots"].items():
        for shot in shots:
            assert shot["is_history_style"] is True


def test_researcher_sparse_profile_flag(case_file):
    assert isinstance(case_file["sparse_profile"], bool)


def test_researcher_unknown_character_raises(researcher):
    with pytest.raises(ValueError, match="not found"):
        researcher.research("不存在的人物xyz")


# ── _summarize_case_file ──────────────────────────────────────────────────────

def test_summarize_contains_character(case_file):
    summary = _summarize_case_file(case_file)
    assert "吕归尘" in summary


def test_summarize_contains_faction(case_file):
    summary = _summarize_case_file(case_file)
    assert "青阳部" in summary


def test_summarize_contains_events(case_file):
    summary = _summarize_case_file(case_file)
    assert "事件列表" in summary


# ── PlannerAgent (mock LLM) ───────────────────────────────────────────────────

class _MockLLM:
    """Returns a valid Outline JSON without hitting the real API."""

    def chat_json(self, messages, **kwargs):
        return {
            "character": "吕归尘",
            "sections": [
                {
                    "name": "起首",
                    "key_points": ["胤末燮初，天下大乱", "北陆草原七部争雄"],
                    "required_source_ids": [],
                    "tone_notes": "仿《大燮河汉书》笔法，凝练古文",
                },
                {
                    "name": "家世",
                    "key_points": ["吕氏帕苏尔，青阳大君之子", "蛮族剑齿豹家族血脉"],
                    "required_source_ids": [],
                    "tone_notes": "二十四史列传家世写法",
                },
                {
                    "name": "生平",
                    "key_points": ["质子真颜部", "救父杀狼", "南行东陆"],
                    "required_source_ids": ["吕归尘出生", "吕归尘救父"],
                    "tone_notes": "古文骨架嵌入白话场景",
                },
                {
                    "name": "评价",
                    "key_points": ["谥昭武公", "后世史家论其功过"],
                    "required_source_ids": [],
                    "tone_notes": "议论性古文，引《青阳纪年》",
                },
            ],
        }


@pytest.fixture(scope="module")
def planner():
    return PlannerAgent(_MockLLM())


def test_planner_returns_outline(planner, case_file):
    outline = planner.plan(case_file)
    assert outline["character"] == "吕归尘"
    assert len(outline["sections"]) == 4


def test_planner_section_names(planner, case_file):
    outline = planner.plan(case_file)
    names = [s["name"] for s in outline["sections"]]
    assert names == ["起首", "家世", "生平", "评价"]


def test_planner_sections_have_key_points(planner, case_file):
    outline = planner.plan(case_file)
    for section in outline["sections"]:
        assert "key_points" in section
        assert isinstance(section["key_points"], list)
        assert len(section["key_points"]) >= 1


def test_planner_sections_have_tone_notes(planner, case_file):
    outline = planner.plan(case_file)
    for section in outline["sections"]:
        assert "tone_notes" in section
        assert isinstance(section["tone_notes"], str)


def test_planner_invalid_llm_response_raises():
    class _BadLLM:
        def chat_json(self, messages, **kwargs):
            return {"bad_key": "bad_value"}

    agent = PlannerAgent(_BadLLM())
    with pytest.raises(ValueError, match="unexpected structure"):
        agent.plan({
            "character": "吕归尘",
            "person": {},
            "events": [],
            "relations": {},
            "event_count": 0,
            "sparse_profile": False,
            "style_shots": {},
            "scene_excerpts": [],
        })
