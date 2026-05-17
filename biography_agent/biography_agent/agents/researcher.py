"""Researcher Agent — pure retrieval, no LLM.

Assembles a CaseFile dict for a given character by querying:
  - GraphStore  (person node, events, relations)
  - SceneIndex  (narrative scene excerpts from 缥缈录)
  - StyleIndex  (A+ history-style shots per section type)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from biography_agent.agents.base import BaseAgent

if TYPE_CHECKING:
    from biography_agent.tools.graph import GraphStore
    from biography_agent.retrieval.scene_index import SceneIndex
    from biography_agent.retrieval.style_index import StyleIndex

_SECTIONS = ["起首", "家世", "生平", "评价"]


class ResearcherAgent(BaseAgent):

    def __init__(
        self,
        graph: "GraphStore",
        scene_index: "SceneIndex",
        style_index: "StyleIndex",
        scene_k: int = 10,
        style_k: int = 3,
    ) -> None:
        self._graph = graph
        self._scene = scene_index
        self._style = style_index
        self._scene_k = scene_k
        self._style_k = style_k

    def research(self, character: str) -> dict:
        """Return a CaseFile dict for character.

        Schema:
          character       str
          person          node dict (entity_type==Person)
          events          list of event node dicts (topo-sorted)
          relations       dict[relation_type -> list[neighbor_name]]
          event_count     int
          sparse_profile  bool
          scene_excerpts  list of chunk dicts (from SceneIndex)
          style_shots     dict[section_type -> list[chunk dicts]]
        """
        mat = self._graph.get_biography_material(character)

        scene_excerpts = self._scene.retrieve(character, k=self._scene_k)

        style_shots: dict[str, list[dict]] = {}
        for section in _SECTIONS:
            style_shots[section] = self._style.retrieve(
                section, character=character, k=self._style_k
            )

        return {
            "character": character,
            "person": mat["person"],
            "events": mat["events"],
            "relations": mat["relations"],
            "event_count": mat["event_count"],
            "sparse_profile": mat["sparse_profile"],
            "scene_excerpts": scene_excerpts,
            "style_shots": style_shots,
        }
