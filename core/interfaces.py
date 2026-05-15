from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Iterator
from .models import WikiPage, KnowledgeGraph


class PageSource(ABC):
    @abstractmethod
    def pages(self) -> Iterator[WikiPage]: ...


class Extractor(ABC):
    @abstractmethod
    def extract(self, pages: list[WikiPage], kg: KnowledgeGraph) -> None: ...


class GraphStore(ABC):
    @abstractmethod
    def save(self, kg: KnowledgeGraph) -> None: ...

    @abstractmethod
    def load(self) -> KnowledgeGraph: ...


class LLMBackend(ABC):
    @abstractmethod
    def complete(self, prompt: str, *, max_tokens: int = 512) -> str: ...
