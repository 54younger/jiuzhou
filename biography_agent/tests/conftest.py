import pytest
from pathlib import Path
from biography_agent.tools.graph import GraphStore
from biography_agent.tools.ner import EntityExtractor

_DATA = Path(__file__).parent.parent.parent / "gragh_preparation" / "duild_graph" / "output" / "full"


@pytest.fixture(scope="session")
def graph() -> GraphStore:
    return GraphStore.from_files(_DATA / "nodes.json", _DATA / "edges.json")


@pytest.fixture(scope="session")
def extractor(graph: GraphStore) -> EntityExtractor:
    return EntityExtractor.from_graph(graph)
