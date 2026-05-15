from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class WikiPage:
    page_id:   int
    title:     str
    wikitext:  str
    namespace: int = 0


@dataclass
class Entity:
    id:          str
    label:       str
    entity_type: str
    properties:  dict = field(default_factory=dict)
    sources:     list[str] = field(default_factory=list)


@dataclass
class Relation:
    source:     str
    target:     str
    relation:   str
    confidence: float = 1.0
    evidence:   str   = ""


@dataclass
class KnowledgeGraph:
    entities:  dict[str, Entity] = field(default_factory=dict)
    relations: list[Relation]    = field(default_factory=list)

    def add_entity(self, e: Entity) -> None:
        if e.id not in self.entities:
            self.entities[e.id] = e

    def add_relation(self, r: Relation) -> None:
        self.relations.append(r)

    def merge(self, other: "KnowledgeGraph") -> None:
        for e in other.entities.values():
            self.add_entity(e)
        self.relations.extend(other.relations)

    def subgraph(self, entity_types: set[str]) -> "KnowledgeGraph":
        """返回只包含指定实体类型、且两端均在其中的关系的子图。"""
        new_kg = KnowledgeGraph()
        for e in self.entities.values():
            if e.entity_type in entity_types:
                new_kg.add_entity(e)
        kept = set(new_kg.entities)
        for r in self.relations:
            if r.source in kept and r.target in kept:
                new_kg.add_relation(r)
        return new_kg

    @property
    def stats(self) -> dict:
        rel_counts: dict[str, int] = {}
        for r in self.relations:
            rel_counts[r.relation] = rel_counts.get(r.relation, 0) + 1
        return {
            "entities":  len(self.entities),
            "relations": len(self.relations),
            "rel_types": rel_counts,
        }
