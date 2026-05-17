"""End-to-end pipeline tests using mock agents."""

from __future__ import annotations

import pytest

from biography_agent.orchestration.blackboard import Blackboard
from biography_agent.orchestration.pipeline import BiographyPipeline


# ── Mock agents ───────────────────────────────────────────────────────────────

class _MockResearcher:
    def research(self, character: str) -> dict:
        return {
            "character": character,
            "person": {
                "id": character,
                "entity_type": "Person",
                "properties": {"faction": "青阳部", "race": "蛮族", "era": "胤末", "title_honor": "昭武公", "position": "世子", "summary": "世子也"},
            },
            "events": [
                {"id": "事件A", "entity_type": "Event", "properties": {"description": "出生于北都城"}},
                {"id": "事件B", "entity_type": "Event", "properties": {"description": "质子真颜部"}},
            ],
            "relations": {"父子": [{"id": "吕大君", "entity_type": "Person"}]},
            "event_count": 2,
            "sparse_profile": False,
            "scene_excerpts": [],
            "style_shots": {"起首": [], "家世": [], "生平": [], "评价": []},
        }


class _MockPlanner:
    def plan(self, case_file: dict) -> dict:
        return {
            "character": case_file["character"],
            "sections": [
                {"name": s, "key_points": ["要点"], "required_source_ids": [], "tone_notes": "古文"}
                for s in ["起首", "家世", "生平", "评价"]
            ],
        }


class _MockWriter:
    def write_section(self, section_name: str, outline_section: dict, case_file: dict) -> dict:
        return {"section_name": section_name, "text": f"{section_name}段落正文。", "tokens_used": 20}


class _MockCriticPass:
    def critique(self, draft, case_file, section_name, mode="F"):
        return {"mode": mode, "pass": True, "issues": [], "overall_feedback": "通过"}

    def has_critical_issues(self, result):
        return False


class _MockCriticFail:
    """Returns a critical issue on first call per section, then passes on retry."""

    def __init__(self):
        self._calls: dict[str, int] = {}

    def critique(self, draft, case_file, section_name, mode="F"):
        if mode != "F":
            return {"mode": mode, "pass": True, "issues": [], "overall_feedback": "风格良好"}
        count = self._calls.get(section_name, 0)
        self._calls[section_name] = count + 1
        if count == 0:
            return {
                "mode": "F", "pass": False,
                "issues": [{"severity": "critical", "description": "错误", "suggestion": "修正"}],
                "overall_feedback": "有错误",
            }
        return {"mode": "F", "pass": True, "issues": [], "overall_feedback": "通过"}

    def has_critical_issues(self, result):
        return any(i.get("severity") == "critical" for i in result.get("issues", []))


# ── Blackboard tests ──────────────────────────────────────────────────────────

def test_blackboard_initial_state():
    bb = Blackboard("吕归尘")
    assert bb.character == "吕归尘"
    assert not bb.is_section_committed("起首")


def test_blackboard_set_and_get_draft():
    bb = Blackboard("吕归尘")
    bb.set_draft("起首", "测试起首文本")
    assert bb.get_draft("起首") == "测试起首文本"


def test_blackboard_commit_section():
    bb = Blackboard("吕归尘")
    bb.set_draft("家世", "家世草稿")
    bb.commit_section("家世", "家世定稿")
    assert bb.is_section_committed("家世")
    assert bb.get_final("家世") == "家世定稿"


def test_blackboard_biography_text():
    bb = Blackboard("吕归尘")
    bb.commit_section("起首", "起首定稿。")
    bb.commit_section("评价", "评价定稿。")
    text = bb.biography_text()
    assert "吕归尘传" in text
    assert "起首" in text
    assert "评价" in text


def test_blackboard_report_counts():
    bb = Blackboard("吕归尘")
    bb.set_critique("起首", "F", {"pass": False})
    bb.set_critique("起首", "S", {"pass": False})
    report = bb.report()
    assert report["hallucination_flags"] == 1
    assert report["style_warnings"] == 1


def test_blackboard_save(tmp_path):
    bb = Blackboard("测试人物")
    bb.commit_section("起首", "起首。")
    md_path, json_path = bb.save(output_dir=tmp_path)
    assert md_path.exists()
    assert json_path.exists()
    assert "测试人物传" in md_path.read_text(encoding="utf-8")


# ── Pipeline integration tests ────────────────────────────────────────────────

@pytest.fixture
def pipeline_pass():
    return BiographyPipeline(
        researcher=_MockResearcher(),
        planner=_MockPlanner(),
        writer=_MockWriter(),
        critic=_MockCriticPass(),
        max_revisions=1,
        verbose=False,
    )


@pytest.fixture
def pipeline_with_revision():
    return BiographyPipeline(
        researcher=_MockResearcher(),
        planner=_MockPlanner(),
        writer=_MockWriter(),
        critic=_MockCriticFail(),
        max_revisions=2,
        verbose=False,
    )


def test_pipeline_runs_all_sections(pipeline_pass):
    bb = pipeline_pass.run("吕归尘")
    for section in ["起首", "家世", "生平", "评价"]:
        assert bb.is_section_committed(section)


def test_pipeline_biography_text(pipeline_pass):
    bb = pipeline_pass.run("吕归尘")
    text = bb.biography_text()
    assert "吕归尘传" in text
    assert len(text) > 50


def test_pipeline_revision_triggers(pipeline_with_revision):
    bb = pipeline_with_revision.run("吕归尘")
    report = bb.report()
    total_revisions = sum(report["revision_counts"].values())
    assert total_revisions >= 1


def test_pipeline_report_structure(pipeline_pass):
    bb = pipeline_pass.run("吕归尘")
    report = bb.report()
    assert "total_tokens" in report
    assert "revision_counts" in report
    assert "hallucination_flags" in report
    assert "style_warnings" in report


def test_pipeline_save(pipeline_pass, tmp_path):
    bb = pipeline_pass.run("吕归尘")
    md_path, json_path = bb.save(output_dir=tmp_path)
    assert md_path.exists()
    assert json_path.exists()
