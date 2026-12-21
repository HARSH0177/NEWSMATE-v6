"""A low similarity score defers to the existing provider ranking."""
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from retrieval import EvidenceIndex, Hit


class State(TypedDict, total=False):
    claim: str
    hits: list[Hit]
    route: str
    promote: list[str]


def build_graph(index: EvidenceIndex, threshold: float):
    def retrieve(state: State) -> dict:
        return {"hits": index.search(state["claim"])}

    def choose(state: State) -> str:
        hits = state["hits"]
        return "prioritize" if hits and hits[0]["score"] >= threshold else "keep_order"

    def prioritize(state: State) -> dict:
        ids = [h["source"] for h in state["hits"] if h["score"] >= threshold]
        return {"route": "prioritize", "promote": ids}

    def keep_order(state: State) -> dict:
        return {"route": "keep_order", "promote": []}

    graph = StateGraph(State)
    graph.add_node("retrieve", retrieve)
    graph.add_node("prioritize", prioritize)
    graph.add_node("keep_order", keep_order)
    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges("retrieve", choose, ["prioritize", "keep_order"])
    graph.add_edge("prioritize", END)
    graph.add_edge("keep_order", END)
    return graph.compile()
