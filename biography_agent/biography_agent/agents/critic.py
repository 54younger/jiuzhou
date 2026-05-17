"""Critic Agent — fact-check (Mode F) and style review (Mode S).

Mode F: verifies generated text against the knowledge graph (relations, events).
Mode S: checks language style matches the target section type.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from biography_agent.agents.base import BaseAgent

if TYPE_CHECKING:
    from biography_agent.llm.deepseek import DeepSeekClient
    from biography_agent.tools.graph import GraphStore

CriticMode = Literal["F", "S"]


def _fmt(template: str, **kwargs: str) -> str:
    """Replace {key} placeholders using str.replace — safe against JSON braces in template."""
    result = template
    for key, value in kwargs.items():
        result = result.replace("{" + key + "}", value)
    return result


class CriticAgent(BaseAgent):

    def __init__(self, llm: "DeepSeekClient", graph: "GraphStore") -> None:
        self._llm = llm
        self._graph = graph
        self._prompt_template = self._load_prompt("critic.md")

    def critique(
        self,
        draft_text: str,
        case_file: dict,
        section_name: str,
        mode: CriticMode = "F",
    ) -> dict:
        """Return critique result dict.

        Returns: {mode, pass, issues: [{severity, description, suggestion}], overall_feedback}
        """
        if mode == "F":
            prompt = self._build_fact_prompt(draft_text, case_file)
        else:
            prompt = self._build_style_prompt(draft_text, section_name)

        result = self._llm.chat_json(
            [{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=1024,
        )

        result.setdefault("mode", mode)
        result.setdefault("pass", True)
        result.setdefault("issues", [])
        result.setdefault("overall_feedback", "")
        return result

    def has_critical_issues(self, critique_result: dict) -> bool:
        return any(i.get("severity") == "critical" for i in critique_result.get("issues", []))

    def _build_fact_prompt(self, draft_text: str, case_file: dict) -> str:
        person = case_file.get("person", {})
        props = person.get("properties", {})

        person_facts = (
            f"势力：{props.get('faction', '未知')}，"
            f"种族：{props.get('race', '未知')}，"
            f"称号：{props.get('title_honor', '')}，"
            f"职位：{props.get('position', '')}"
        )
        relation_facts = "\n".join(
            f"- {rel}：{', '.join((n['id'] if isinstance(n, dict) else str(n)) for n in nodes[:4])}"
            for rel, nodes in case_file.get("relations", {}).items()
        )
        event_facts = "\n".join(
            f"- {e['id']}：{e.get('properties', {}).get('description', '')[:80]}"
            for e in case_file.get("events", [])[:15]
        )

        filled = _fmt(
            self._prompt_template,
            person_facts=person_facts,
            relation_facts=relation_facts,
            event_facts=event_facts,
            draft_text=draft_text,
            style_target="（模式F，跳过风格检查）",
        )
        if "## 模式 S：风格一致性" in filled:
            filled = filled.split("## 模式 S：风格一致性")[0]
        return filled

    def _build_style_prompt(self, draft_text: str, section_name: str) -> str:
        style_targets = {
            "起首": "凝练古文，史家俯瞰视角，可引虚构史书，禁用现代用语",
            "家世": "古文为主，二十四史列传家世写法，门第追溯",
            "生平": "混合体：古文骨架串联 + 白话场景嵌入，节奏流畅",
            "评价": "议论性古文，后世史家口吻，盖棺论定",
        }
        style_target = style_targets.get(section_name, "古文风格")

        filled = _fmt(
            self._prompt_template,
            person_facts="（模式S，跳过事实检查）",
            relation_facts="",
            event_facts="",
            draft_text=draft_text,
            style_target=style_target,
        )
        if "## 模式 S：风格一致性" in filled:
            filled = filled.split("## 模式 S：风格一致性")[1]
        return filled
