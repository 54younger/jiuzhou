"""Writer Agent — section-by-section biography text generation.

Each call generates one section (起首/家世/生平/评价) by:
  1. Retrieving section-specific style shots (mid-generation retrieval)
  2. Building a focused prompt with events, relations, style shots, scene excerpts
  3. Calling DeepSeek to generate the section text
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from biography_agent.agents.base import BaseAgent

if TYPE_CHECKING:
    from biography_agent.llm.deepseek import DeepSeekClient
    from biography_agent.retrieval.scene_index import SceneIndex
    from biography_agent.retrieval.style_index import StyleIndex

_SECTION_MAX_TOKENS = {
    "起首": 600,
    "家世": 500,
    "生平": 1200,
    "评价": 400,
}


class WriterAgent(BaseAgent):

    def __init__(
        self,
        llm: "DeepSeekClient",
        scene_index: "SceneIndex",
        style_index: "StyleIndex",
    ) -> None:
        self._llm = llm
        self._scene = scene_index
        self._style = style_index
        self._prompt_template = self._load_prompt("writer_section.md")

    def write_section(
        self,
        section_name: str,
        outline_section: dict,
        case_file: dict,
    ) -> dict:
        """Generate text for one biography section.

        Returns: {section_name, text, tokens_used}
        """
        character = case_file["character"]

        # Mid-generation retrieval: fresh style + scene shots per section
        style_shots = self._style.retrieve(section_name, character=character, k=3)
        scene_excerpts = self._scene.retrieve(
            character,
            event_hint=" ".join(outline_section.get("key_points", [])[:3]),
            k=4,
        )

        prompt = self._build_prompt(
            section_name=section_name,
            outline_section=outline_section,
            case_file=case_file,
            style_shots=style_shots,
            scene_excerpts=scene_excerpts,
        )

        max_tok = _SECTION_MAX_TOKENS.get(section_name, 800)
        text = self._llm.chat(
            [{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=max_tok,
        )

        return {
            "section_name": section_name,
            "text": text.strip(),
            "tokens_used": len(text),
        }

    def _build_prompt(
        self,
        section_name: str,
        outline_section: dict,
        case_file: dict,
        style_shots: list[dict],
        scene_excerpts: list[dict],
    ) -> str:
        key_points = "\n".join(f"- {p}" for p in outline_section.get("key_points", []))
        tone_notes = outline_section.get("tone_notes", "")

        required_ids = set(outline_section.get("required_source_ids", []))
        events = case_file.get("events", [])
        relevant = [e for e in events if e["id"] in required_ids]
        others = [e for e in events if e["id"] not in required_ids]
        shown_events = (relevant + others)[:12]
        events_text = "\n".join(
            f"- {e['id']}：{e.get('properties', {}).get('description', '')[:100]}"
            for e in shown_events
        ) or "（暂无相关事件）"

        relations_text = "\n".join(
            f"- {rel}：{', '.join((n['id'] if isinstance(n, dict) else str(n)) for n in nodes[:4])}"
            for rel, nodes in case_file.get("relations", {}).items()
        ) or "（暂无关系数据）"

        style_shots_text = "\n\n".join(
            f"【范本{i+1}】\n{shot['text'][:300]}"
            for i, shot in enumerate(style_shots)
        ) or "（暂无风格范本）"

        scene_excerpts_text = "\n\n".join(
            f"【场景{i+1}·{chunk.get('section_hint','')}】\n{chunk['text'][:250]}"
            for i, chunk in enumerate(scene_excerpts)
        ) or "（暂无场景片段）"

        return self._prompt_template.format(
            section_name=section_name,
            key_points=key_points,
            tone_notes=tone_notes,
            events_text=events_text,
            relations_text=relations_text,
            style_shots_text=style_shots_text,
            scene_excerpts_text=scene_excerpts_text,
        )
