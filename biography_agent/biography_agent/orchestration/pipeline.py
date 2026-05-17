"""Section-level reflection loop pipeline.

For each section:
  1. Writer generates draft
  2. Critic Mode F checks facts
  3. If critical issues → Writer revises (up to max_revisions)
  4. Critic Mode S checks style
  5. Commit to Blackboard
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from biography_agent.orchestration.blackboard import Blackboard

if TYPE_CHECKING:
    from biography_agent.agents.researcher import ResearcherAgent
    from biography_agent.agents.planner import PlannerAgent
    from biography_agent.agents.writer import WriterAgent
    from biography_agent.agents.critic import CriticAgent


class BiographyPipeline:

    def __init__(
        self,
        researcher: "ResearcherAgent",
        planner: "PlannerAgent",
        writer: "WriterAgent",
        critic: "CriticAgent",
        max_revisions: int = 2,
        verbose: bool = True,
    ) -> None:
        self._researcher = researcher
        self._planner = planner
        self._writer = writer
        self._critic = critic
        self._max_revisions = max_revisions
        self._verbose = verbose

    def run(self, character: str) -> Blackboard:
        """Execute full pipeline for character. Returns completed Blackboard."""
        bb = Blackboard(character)

        if self._verbose:
            print(f"[Pipeline] Researching {character}...")
        case_file = self._researcher.research(character)

        if self._verbose:
            print(f"[Pipeline] Planning outline ({case_file['event_count']} events)...")
        outline = self._planner.plan(case_file)

        for section_spec in outline["sections"]:
            section_name = section_spec["name"]
            self._run_section(section_name, section_spec, case_file, bb)

        return bb

    def _run_section(
        self,
        section_name: str,
        section_spec: dict,
        case_file: dict,
        bb: Blackboard,
    ) -> None:
        if self._verbose:
            print(f"  [Section] {section_name} — generating...")

        result = self._writer.write_section(section_name, section_spec, case_file)
        draft = result["text"]
        bb.set_draft(section_name, draft, tokens=result.get("tokens_used", 0))

        # Reflection loop: Mode F fact-check with revision
        for attempt in range(self._max_revisions + 1):
            critique_f = self._critic.critique(draft, case_file, section_name, mode="F")
            bb.set_critique(section_name, "F", critique_f)

            if critique_f.get("pass") or not self._critic.has_critical_issues(critique_f):
                break

            if attempt < self._max_revisions:
                if self._verbose:
                    issues = critique_f.get("issues", [])
                    print(f"    [Critic F] {len(issues)} issue(s), revising...")
                revision_spec = dict(section_spec)
                feedback = "; ".join(
                    i.get("suggestion", i.get("description", ""))
                    for i in critique_f.get("issues", [])
                    if i.get("severity") == "critical"
                )
                revision_spec["tone_notes"] = (
                    section_spec.get("tone_notes", "") + f"\n[修订要求] {feedback}"
                )
                result = self._writer.write_section(section_name, revision_spec, case_file)
                draft = result["text"]
                bb.set_draft(section_name, draft, tokens=result.get("tokens_used", 0))
                bb.increment_revision(section_name)

        # Mode S style check — informational only
        critique_s = self._critic.critique(draft, case_file, section_name, mode="S")
        bb.set_critique(section_name, "S", critique_s)

        bb.commit_section(section_name, draft)

        if self._verbose:
            revs = bb.report()["revision_counts"][section_name]
            print(f"    [Committed] {section_name} ({revs} revision(s))")
