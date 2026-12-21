"""Compare document retrieval and abstention. Labels never enter the document index."""
from pathlib import Path
import csv
import json
from retrieval import EvidenceIndex
from workflow import build_graph

HERE = Path(__file__).parent / "fixtures"


def load_data():
    articles = json.loads((HERE / "articles.json").read_text("utf-8"))
    queries = json.loads((HERE / "queries.json").read_text("utf-8"))
    return articles, queries


def calibrate(index, cases):
    """Maximize balanced accuracy for routing on development claims only."""
    scores = [(index.search(q)[0]["score"], expected is not None) for q, expected in cases]
    def balanced(t):
        pos = [s >= t for s, yes in scores if yes]
        neg = [s < t for s, yes in scores if not yes]
        return (sum(pos)/len(pos) + sum(neg)/len(neg))/2
    # Prefer a stricter threshold on ties.
    return max([i/100 for i in range(101)], key=lambda t: (balanced(t), t))


def score(graph, cases):
    details = []
    for claim, expected in cases:
        state = graph.invoke({"claim": claim})
        ranked = [h["source"] for h in state["hits"]]
        rank = ranked.index(expected)+1 if expected in ranked else 0
        details.append({"claim": claim, "expected": expected or "", "rank_in_top3": rank,
            "top_source": ranked[0], "similarity": state["hits"][0]["score"],
            "route": state["route"]})
    pos = [d for d in details if d["expected"]]
    neg = [d for d in details if not d["expected"]]
    metrics = {
        "hit1": sum(d["rank_in_top3"] == 1 for d in pos),
        "hit3": sum(d["rank_in_top3"] > 0 for d in pos),
        "answerable": len(pos),
        "wrong_abstentions": sum(d["route"]=="keep_order" for d in pos),
        "correct_abstentions": sum(d["route"]=="keep_order" for d in neg),
        "unsupported": len(neg),
    }
    return metrics, details


def run():
    docs, qa = load_data()
    results, traces = [], []
    for model in ("L6","L12"):
        for size in (20,44):
            index = EvidenceIndex(docs, model, size)
            try:
                threshold = calibrate(index, qa["dev"])
                metrics, details = score(build_graph(index, threshold), qa["test"])
                config = {"model": model, "window_words": size, "threshold": threshold}
                results.append({**config, **metrics})
                traces.extend({**config, **d} for d in details)
                print(model, size, "words | top 1", metrics["hit1"], "/", metrics["answerable"],
                      "| top 3", metrics["hit3"], "/", metrics["answerable"],
                      "| correct abstentions", metrics["correct_abstentions"], "/", metrics["unsupported"],
                      "| wrong abstentions", metrics["wrong_abstentions"], flush=True)
            finally:
                index.close()
    out = HERE.parent / "results"
    out.mkdir(exist_ok=True)
    for name, rows in [("summary",results), ("trace",traces)]:
        with (out / (name+".csv")).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    return results


if __name__ == "__main__":
    run()
