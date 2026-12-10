"""Search over the chunks.

We use two searches together (a "hybrid" search):
  1. Vector search: Gemini embeddings saved as a numpy file (index/vectors.npy).
     The book has only ~150 chunks, so a plain numpy dot product is instant and we do
     not need FAISS (FAISS's DLL is also blocked by Windows Smart App Control). Finds chunks with
     the same *meaning* even when the words are different.
  2. Keyword search (BM25). Finds exact words like "ridge", "k-NN" or "Table 3.5.1",
     which embeddings sometimes miss.
The two ranked lists are merged with Reciprocal Rank Fusion (RRF).
If the question names a table or figure (e.g. "Figure 7.1.1"), that chunk is always added.
"""
import json
import logging
import re

import numpy as np
from rank_bm25 import BM25Okapi

from app import config, llm

log = logging.getLogger(__name__)

CHUNKS_FILE = config.INDEX_DIR / "chunks.json"
VECTORS_FILE = config.INDEX_DIR / "vectors.npy"


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:[-.][a-z0-9]+)*", text.lower())


def chunk_search_text(chunk: dict) -> str:
    """Text that we embed / search: section and label added so they help matching."""
    head = f"[{chunk['section']}] {chunk['label']}".strip()
    return f"{head}\n{chunk['text']}"


def build_index(chunks: list[dict], with_embeddings: bool = True) -> None:
    config.INDEX_DIR.mkdir(exist_ok=True)
    CHUNKS_FILE.write_text(json.dumps(chunks, indent=1, ensure_ascii=False), encoding="utf-8")
    if not with_embeddings:
        VECTORS_FILE.unlink(missing_ok=True)
        return
    vectors = llm.embed([chunk_search_text(c) for c in chunks])
    np.save(VECTORS_FILE, vectors)   # normalised, so a dot product = cosine similarity


class Retriever:
    def __init__(self):
        if not CHUNKS_FILE.exists():
            raise FileNotFoundError(
                "Index not found. Run `python -m scripts.build_index` first.")
        self.chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
        self.by_label = {c["label"].lower(): c for c in self.chunks if c["label"]}
        self.bm25 = BM25Okapi([tokenize(chunk_search_text(c)) for c in self.chunks])
        self.vectors = np.load(VECTORS_FILE) if VECTORS_FILE.exists() else None
        if self.vectors is None:
            log.warning("No vectors.npy found: using keyword search only.")

    def _vector_ranking(self, question: str, n: int) -> list[int]:
        if self.vectors is None:
            return []
        try:
            q = llm.embed([question], is_query=True)
        except llm.LLMError as exc:
            log.warning("Embedding failed, keyword search only: %s", exc)
            return []
        scores = self.vectors @ q[0]          # cosine similarity with every chunk
        return [int(i) for i in np.argsort(scores)[::-1][:n]]

    def _keyword_ranking(self, question: str, n: int) -> list[int]:
        scores = self.bm25.get_scores(tokenize(question))
        order = np.argsort(scores)[::-1][:n]
        return [int(i) for i in order if scores[i] > 0]

    def search(self, question: str, k: int = config.TOP_K) -> list[dict]:
        n = max(k * 2, 10)
        fused: dict[int, float] = {}
        for ranking in (self._vector_ranking(question, n), self._keyword_ranking(question, n)):
            for rank, idx in enumerate(ranking):
                fused[idx] = fused.get(idx, 0.0) + 1.0 / (60 + rank)   # RRF formula
        best = sorted(fused, key=fused.get, reverse=True)[:k]
        results = [self.chunks[i] for i in best]

        # A question that names "Table 3.5.1" or "Figure 7.1.1" always gets that chunk.
        for ref in re.findall(r"(?:table|figure|fig\.)\s*[a-z]?\.?\d+(?:\.\d+)*", question.lower()):
            ref = re.sub(r"^fig\.\s*", "figure ", ref)
            ref = re.sub(r"\s+", " ", ref)
            chunk = self.by_label.get(ref)
            if chunk and chunk not in results:
                results.insert(0, chunk)
        return results
