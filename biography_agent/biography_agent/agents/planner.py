"""Planner Agent — LLM-powered outline generation.

Takes a CaseFile dict produced by ResearcherAgent and returns an Outline dict
with four sections (起首/家世/生平/评价), each containing key_points,
required_source_ids, and tone_notes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from biography_agent.agents.base import BaseAgent

if TYPE_CHECKING:
    from biography_agent.llm.deepseek import DeepSeekClient

_SECTIONS = ["起首", "家世", "生平", "评价"]


def _summarize_case_file(case_file: dict) -> str:
    """Format CaseFile into a compact prompt-friendly summary."""
    char = case_file["character"]
    person = case_file.get("person", {})
    props = person.get("properties", {})

    lines = [
        f"人物：{char}",
        f"势力：{props.get('faction', '未知')}",
        f"种族：{props.get('race', '未知')}",
        f"时代：{props.get('era', '未知')}",
        f"称号：{props.get('title_honor', '')}",
        f"职位：{props.get('position', '')}",
        f"概述：{props.get('summary', '')}",
        "",
        f"事件数量：{case_file.get('event_count', 0)}",
        "事件列表（拓扑顺序）：",
    ]

    for evt in case_file.get("events", [])[:20]:
        eid = evt.get("id", "")
        desc = evt.get("properties", {}).get("description", "")
        etime = evt.get("properties", {}).get("event_time", "")
        time_str = f"[{etime}] " if etime else ""
        lines.append(f"  - {time_str}{eid}：{desc[:80]}")

    lines.append("")
    lines.append("主要关系：")
    for rel, neighbors in case_file.get("relations", {}).items():
        # neighbors is a list of node dicts with "id" field
        names = ", ".join(
            (n["id"] if isinstance(n, dict) else str(n))[:8]
            for n in neighbors[:5]
        )
        lines.append(f"  {rel}：{names}")

    lines.append("")
    lines.append("可用风格范本（A+）：")
    for section, shots in case_file.get("style_shots", {}).items():
        if shots:
            snippet = shots[0]["text"][:60].replace("\n", " ")
            lines.append(f"  [{section}] {snippet}…")

    return "\n".join(lines)


class PlannerAgent(BaseAgent):

    def __init__(self, llm: "DeepSeekClient") -> None:
        self._llm = llm
        self._system_prompt = self._load_prompt("planner.md")

    def plan(self, case_file: dict) -> dict:
        """Return an Outline dict for case_file.

        Outline schema:
          character  str
          sections   list of {name, key_points, required_source_ids, tone_notes}
        """
        summary = _summarize_case_file(case_file)
        system = self._system_prompt.replace("{case_file_summary}", summary)

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"请为《{case_file['character']}传》规划写作纲要。"},
        ]

        result = self._llm.chat_json(messages, temperature=0.3, max_tokens=2048)

        if not isinstance(result, dict) or "sections" not in result:
            raise ValueError(f"Planner LLM returned unexpected structure: {result!r}")

        sections = result["sections"]
        if len(sections) != 4 or [s["name"] for s in sections] != _SECTIONS:
            section_map = {s["name"]: s for s in sections if isinstance(s, dict)}
            sections = [
                section_map.get(name, {"name": name, "key_points": [], "required_source_ids": [], "tone_notes": ""})
                for name in _SECTIONS
            ]
            result["sections"] = sections

        result.setdefault("character", case_file["character"])
        return result
