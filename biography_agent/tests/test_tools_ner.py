from biography_agent.tools.ner import EntityExtractor


def test_extract_single_name(extractor: EntityExtractor) -> None:
    hits = extractor.extract_names("吕归尘是青阳部的世子")
    assert "吕归尘" in hits


def test_extract_multiple_names(extractor: EntityExtractor) -> None:
    text = "吕归尘与姬野在南淮相遇，息衍为其师"
    hits = extractor.extract_names(text)
    assert "吕归尘" in hits
    assert "姬野" in hits


def test_no_overlapping_spans(extractor: EntityExtractor) -> None:
    text = "七海震宇七海蕊父女"
    results = extractor.extract(text)
    spans = [(r["start"], r["end"]) for r in results]
    for i, (s1, e1) in enumerate(spans):
        for j, (s2, e2) in enumerate(spans):
            if i != j:
                assert e1 <= s2 or e2 <= s1, f"Overlap: {spans[i]} vs {spans[j]}"


def test_no_false_positives_on_random(extractor: EntityExtractor) -> None:
    hits = extractor.extract_names("这是一段没有任何人物名字的普通文本内容")
    assert len(hits) == 0


def test_extract_returns_positions(extractor: EntityExtractor) -> None:
    # Use comma to break any longer entity match starting with 吕归尘
    text = "吕归尘，青阳部世子"
    results = extractor.extract(text)
    lv = next((r for r in results if r["text"] == "吕归尘"), None)
    assert lv is not None
    assert lv["start"] == 0
    assert lv["end"] == 3


def test_extract_names_unique(extractor: EntityExtractor) -> None:
    text = "吕归尘吕归尘"
    names = extractor.extract_names(text)
    assert names.count("吕归尘") == 1
