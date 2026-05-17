"""Tests for WriterAgent and CriticAgent (both with mock LLMs)."""

from __future__ import annotations

import pytest

from biography_agent.agents.writer import WriterAgent
from biography_agent.agents.critic import CriticAgent
from biography_agent.config import BOOK_CHUNKS, STYLE_CORPUS


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def scene_index():
    from biography_agent.retrieval.scene_index import SceneIndex
    if not BOOK_CHUNKS.exists():
        pytest.skip("book_chunks.jsonl not found")
    return SceneIndex.from_jsonl(BOOK_CHUNKS)


@pytest.fixture(scope="module")
def style_index():
    from biography_agent.retrieval.style_index import StyleIndex
    style_path = STYLE_CORPUS / "piaomiao_history.jsonl"
    if not style_path.exists():
        pytest.skip("piaomiao_history.jsonl not found")
    return StyleIndex.from_jsonl(style_path)


@pytest.fixture(scope="module")
def case_file(graph, scene_index, style_index):
    from biography_agent.agents.researcher import ResearcherAgent
    return ResearcherAgent(graph, scene_index, style_index).research("吕归尘")


@pytest.fixture(scope="module")
def outline_section():
    return {
        "name": "起首",
        "key_points": ["胤末燮初，天下大乱", "北陆草原七部争雄"],
        "required_source_ids": [],
        "tone_notes": "仿《大燮河汉书》笔法，凝练古文",
    }


class _WriterMockLLM:
    def chat(self, messages, **kwargs):
        return "初，胤室衰微，诸侯并起。北陆草原，七部争雄，青阳独强，大君临制万里。"


class _CriticPassLLM:
    def chat_json(self, messages, **kwargs):
        return {"mode": "F", "pass": True, "issues": [], "overall_feedback": "事实准确"}


class _CriticFailLLM:
    def chat_json(self, messages, **kwargs):
        return {
            "mode": "F",
            "pass": False,
            "issues": [
                {
                    "severity": "critical",
                    "description": "势力描述有误，文中称'离国'，应为'青阳部'",
                    "suggestion": "改为青阳部",
                }
            ],
            "overall_feedback": "有关键事实错误",
        }


# ── WriterAgent ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def writer(scene_index, style_index):
    return WriterAgent(_WriterMockLLM(), scene_index, style_index)


def test_writer_returns_section_dict(writer, outline_section, case_file):
    result = writer.write_section("起首", outline_section, case_file)
    assert "section_name" in result
    assert "text" in result
    assert "tokens_used" in result


def test_writer_section_name_correct(writer, outline_section, case_file):
    result = writer.write_section("起首", outline_section, case_file)
    assert result["section_name"] == "起首"


def test_writer_text_nonempty(writer, outline_section, case_file):
    result = writer.write_section("起首", outline_section, case_file)
    assert len(result["text"]) > 10


def test_writer_all_sections(writer, case_file):
    sections = [
        {"name": s, "key_points": ["要点"], "required_source_ids": [], "tone_notes": ""}
        for s in ["起首", "家世", "生平", "评价"]
    ]
    for sec in sections:
        result = writer.write_section(sec["name"], sec, case_file)
        assert result["section_name"] == sec["name"]
        assert result["text"]


def test_writer_build_prompt_contains_section(writer, outline_section, case_file):
    prompt = writer._build_prompt("起首", outline_section, case_file, [], [])
    assert "起首" in prompt


# ── CriticAgent ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def critic_pass(graph):
    return CriticAgent(_CriticPassLLM(), graph)


@pytest.fixture(scope="module")
def critic_fail(graph):
    return CriticAgent(_CriticFailLLM(), graph)


SAMPLE_DRAFT = "青阳昭武公吕归尘，青阳部世子也，蛮族剑齿豹家族血脉，幼质真颜，少怀大志。"


def test_critic_fact_mode_pass(critic_pass, case_file):
    result = critic_pass.critique(SAMPLE_DRAFT, case_file, "起首", mode="F")
    assert result["mode"] == "F"
    assert result["pass"] is True
    assert result["issues"] == []


def test_critic_fact_mode_fail(critic_fail, case_file):
    result = critic_fail.critique(SAMPLE_DRAFT, case_file, "起首", mode="F")
    assert result["pass"] is False
    assert len(result["issues"]) >= 1


def test_critic_has_critical_issues(critic_fail, case_file):
    result = critic_fail.critique(SAMPLE_DRAFT, case_file, "起首", mode="F")
    assert critic_fail.has_critical_issues(result) is True


def test_critic_no_critical_issues(critic_pass, case_file):
    result = critic_pass.critique(SAMPLE_DRAFT, case_file, "起首", mode="F")
    assert critic_pass.has_critical_issues(result) is False


def test_critic_style_mode(critic_pass, case_file):
    result = critic_pass.critique(SAMPLE_DRAFT, case_file, "评价", mode="S")
    assert "pass" in result
    assert "issues" in result


def test_critic_result_has_feedback(critic_pass, case_file):
    result = critic_pass.critique(SAMPLE_DRAFT, case_file, "起首", mode="F")
    assert "overall_feedback" in result
