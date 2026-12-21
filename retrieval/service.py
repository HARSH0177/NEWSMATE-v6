"""Private sidecar. Run from this directory with python -m uvicorn service:app."""
from contextlib import asynccontextmanager
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from retrieval import EvidenceIndex, encoder
from workflow import build_graph

# L6 / 44 words. Development cutoff from the small synthetic benchmark.
# This is a ranking heuristic, never a threshold for truth or credibility.
MODEL = "L6"
WINDOW = 44
CUTOFF = 0.50
busy = Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load weights before announcing readiness so the first user doesn't wait.
    encoder(MODEL)(["News retrieval warmup"])
    yield


app = FastAPI(title="NewsMate article ranking", lifespan=lifespan)
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)]


class RankRequest(BaseModel):
    claim: Text
    documents: list[Text] = Field(min_length=1, max_length=25)


@app.get("/health")
def health() -> dict:
    return {"model": MODEL, "window_words": WINDOW, "threshold": CUTOFF}


@app.post("/rank")
def rank(request: RankRequest) -> dict:
    # No queue of stale work after the Node caller times out.
    if not busy.acquire(blocking=False):
        raise HTTPException(status_code=503, detail="Ranker busy")
    try:
        # Indices name candidates in this request only. Never fetch a supplied URL.
        docs = {str(i): text for i, text in enumerate(request.documents)}
        index = EvidenceIndex(docs, MODEL, WINDOW)
        try:
            result = build_graph(index, CUTOFF).invoke({"claim": request.claim})
            return {"route": result["route"], "promote": [int(i) for i in result["promote"]]}
        finally:
            index.close()
    finally:
        busy.release()
