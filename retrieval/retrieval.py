"""CPU embedding and document retrieval for small candidate sets."""
from __future__ import annotations
from functools import lru_cache
from uuid import uuid4
from typing import TypedDict, Callable
import chromadb
import numpy as np


class Hit(TypedDict):
    source: str
    passage: str
    score: float


def chunks(text: str, size: int, overlap: int = 5) -> list[str]:
    """Word windows with overlap, without a duplicate tail."""
    if not 0 <= overlap < size:
        raise ValueError("Require 0 <= overlap < size")
    words = text.split()
    pieces = []
    for start in range(0, len(words), size - overlap):
        pieces.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
    return pieces


@lru_cache(maxsize=2)
def encoder(model: str) -> Callable[[list[str]], list[list[float]]]:
    if model == "L6":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        embed = DefaultEmbeddingFunction()  # all-MiniLM-L6-v2
        return lambda texts: np.asarray(embed(texts), dtype=np.float32).tolist()
    if model != "L12":
        raise ValueError("Choose L6 or L12")
    from huggingface_hub import hf_hub_download
    from tokenizers import Tokenizer
    import onnxruntime as ort

    def fetch(name: str) -> str:
        return hf_hub_download("sentence-transformers/all-MiniLM-L12-v2", name,
            revision="a50ef00143b4d5391434df20ae11632588ac25be")
    tokenizer = Tokenizer.from_file(fetch("tokenizer.json"))
    tokenizer.enable_padding()
    tokenizer.enable_truncation(max_length=128)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(fetch("onnx/model.onnx"), sess_options=options,
                                   providers=["CPUExecutionProvider"])

    def encode(texts: list[str]) -> list[list[float]]:
        # Mean-pool non-padding tokens. Cosine similarity uses unit vectors.
        encoded = tokenizer.encode_batch(texts)
        ids = np.asarray([item.ids for item in encoded], dtype=np.int64)
        mask = np.asarray([item.attention_mask for item in encoded], dtype=np.int64)
        inputs = {"input_ids": ids, "attention_mask": mask,
                  "token_type_ids": np.zeros_like(ids)}
        hidden = session.run(["last_hidden_state"], inputs)[0]
        vectors = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True).clip(1)
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True).clip(1e-12)
        return vectors.astype(np.float32).tolist()
    return encode


class EvidenceIndex:
    """Each run uses its own Chroma collection and one model for documents and queries."""

    def __init__(self, articles: dict[str, str], model: str, size: int):
        self.articles = articles.copy()
        self.encode = encoder(model)
        rows = [(source, passage) for source, doc in articles.items()
                for passage in chunks(doc, size)]
        if not rows:
            raise ValueError("No passages to index")
        self.client = chromadb.EphemeralClient()
        self.name = "news-" + uuid4().hex
        self.collection = self.client.create_collection(
            name=self.name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})
        self.count = len(rows)
        try:
            self._insert(rows)
        except Exception:
            self.close()
            raise

    def _insert(self, rows: list[tuple[str, str]]) -> None:
        for start in range(0, self.count, 32):
            batch = rows[start:start+32]
            docs = [text for _, text in batch]
            self.collection.add(ids=[str(start+i) for i in range(len(batch))],
                documents=docs, embeddings=self.encode(docs),
                metadatas=[{"source": source} for source, _ in batch])

    def search(self, claim: str, k: int = 3) -> list[Hit]:
        if not claim.strip() or k < 1:
            raise ValueError("Use a non-empty claim and a positive k")
        # Search the small candidate set and keep one best chunk per source.
        raw = self.collection.query(query_embeddings=self.encode([claim]),
            n_results=self.count, include=["documents", "metadatas", "distances"])
        hits: dict[str, Hit] = {}
        for meta, doc, dist in zip(raw["metadatas"][0], raw["documents"][0],
                                    raw["distances"][0]):
            source = str(meta["source"])
            if source not in hits:
                hits[source] = Hit(source=source, passage=doc, score=round(1 - dist, 6))
            if len(hits) == k:
                break
        return list(hits.values())

    def close(self) -> None:
        self.client.delete_collection(self.name)
