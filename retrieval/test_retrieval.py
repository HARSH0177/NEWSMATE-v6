"""Run with python -m pytest -q from retrieval/."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import service
from benchmark import load_data, score
from retrieval import EvidenceIndex, chunks
from workflow import build_graph


def graph_for(scores):
    hits = [{"source": str(i), "score": s, "passage": "fixture"} for i, s in enumerate(scores)]
    return build_graph(SimpleNamespace(search=lambda q: hits), 0.5)


def test_overlap():
    assert chunks("0 1 2 3 4 5", 4, 2) == ["0 1 2 3", "2 3 4 5"]


def test_invalid_window():
    with pytest.raises(ValueError):
        chunks("test", 5, 5)


def test_labels_are_separate():
    docs, qa = load_data()
    dev, test = ({q for q, _ in qa[s]} for s in ("dev", "test"))
    assert not dev & test
    assert len(dev) == 10 and len(test) == 16
    assert all(label is None or label in docs for split in qa.values() for _, label in split)


@pytest.mark.parametrize("scores,expected", [
    ([], []), ([0.499], []), ([0.5], ["0"]), ([0.85, 0.51, 0.2], ["0", "1"]),
])
def test_conditional_route(scores, expected):
    out = graph_for(scores).invoke({"claim": "Who rides for free?"})
    assert out["promote"] == expected
    assert out["route"] == ("prioritize" if expected else "keep_order")


def test_retrieval_and_routing_can_disagree():
    metrics, _ = score(graph_for([0.1]), [("Q", "0"), ("R", None)])
    assert metrics["hit1"] == metrics["wrong_abstentions"] == metrics["correct_abstentions"] == 1


def test_api_bounds():
    client = TestClient(service.app)
    for docs in [[], [" "], ["a"] * 26, ["a" * 1601]]:
        assert client.post("/rank", json={"claim": "news", "documents": docs}).status_code == 422


def test_busy_service_declines_work():
    with service.busy:
        response = TestClient(service.app).post("/rank", json={"claim": "Q", "documents": ["x"]})
    assert response.status_code == 503


def test_cleanup_after_failure(monkeypatch):
    closed = []

    class Index:
        def __init__(self, *args):
            pass

        def search(self, claim):
            raise RuntimeError("model failure")

        def close(self):
            closed.append(True)

    monkeypatch.setattr(service, "EvidenceIndex", Index)
    with pytest.raises(RuntimeError, match="model failure"):
        service.rank(service.RankRequest(claim="Q", documents=["text"]))
    assert closed == [True]
    assert not service.busy.locked()


@pytest.mark.skipif(os.environ.get("RUN_MODELS") != "1", reason="requires MiniLM weights")
def test_real_chroma_and_langgraph():
    docs, qa = load_data()
    idx = EvidenceIndex(docs, "L6", 44)
    try:
        first = build_graph(idx, 0.5).invoke({"claim": qa["test"][0][0]})
        assert first["promote"][0] == "bus-fares"
        assert len({h["source"] for h in first["hits"]}) == 3
    finally:
        idx.close()
