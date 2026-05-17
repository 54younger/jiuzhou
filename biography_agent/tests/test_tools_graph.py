from biography_agent.tools.graph import GraphStore


def test_load_counts(graph: GraphStore) -> None:
    assert len(graph._nodes) > 600
    assert len(graph._edges) > 900


def test_get_person_found(graph: GraphStore) -> None:
    node = graph.get_person("吕归尘")
    assert node is not None
    assert node["entity_type"] == "Person"
    assert node["properties"]["faction"] == "青阳部"


def test_get_person_missing(graph: GraphStore) -> None:
    assert graph.get_person("不存在的人物xyz") is None


def test_get_person_event_node_returns_none(graph: GraphStore) -> None:
    assert graph.get_person("吕归尘出生") is None


def test_get_person_events_nonempty(graph: GraphStore) -> None:
    events = graph.get_person_events("吕归尘")
    assert len(events) >= 5
    assert all(e["entity_type"] == "Event" for e in events)


def test_get_person_events_sorted(graph: GraphStore) -> None:
    events = graph.get_person_events("吕归尘")
    ids = [e["id"] for e in events]
    if "吕归尘出生" in ids and "吕归尘杀吕鹰扬" in ids:
        assert ids.index("吕归尘出生") < ids.index("吕归尘杀吕鹰扬")


def test_get_person_neighbors_returns_persons_only(graph: GraphStore) -> None:
    result = graph.get_person_neighbors("吕归尘", hops=1)
    assert "nodes" in result and "edges" in result
    for node in result["nodes"]:
        assert node["entity_type"] == "Person"


def test_verify_relation_exists(graph: GraphStore) -> None:
    r = graph.verify_relation("七海蕊", "七海震宇", "父子")
    assert r["exists"] is True
    assert r["relation"] == "父子"


def test_verify_relation_missing(graph: GraphStore) -> None:
    r = graph.verify_relation("吕归尘", "七海蕊", "父子")
    assert r["exists"] is False


def test_verify_relation_any_type(graph: GraphStore) -> None:
    r = graph.verify_relation("七海蕊", "七海震宇")
    assert r["exists"] is True


def test_get_biography_material_structure(graph: GraphStore) -> None:
    mat = graph.get_biography_material("吕归尘")
    assert mat["person"]["id"] == "吕归尘"
    assert isinstance(mat["relations"], dict)
    assert mat["event_count"] >= 5
    assert isinstance(mat["sparse_profile"], bool)


def test_get_biography_material_unknown_raises(graph: GraphStore) -> None:
    import pytest
    with pytest.raises(ValueError, match="not found"):
        graph.get_biography_material("不存在xyz")


def test_all_persons(graph: GraphStore) -> None:
    persons = graph.all_persons()
    assert len(persons) > 150
    assert all(p["entity_type"] == "Person" for p in persons)
