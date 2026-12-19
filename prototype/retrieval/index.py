"""Four retrievers over the same documents, so the evaluation has something to compare.

  fixed_lexical        600 character chunks, BM25
  structure_lexical    heading chunks, BM25
  structure_dense      heading chunks, hashed term vectors, cosine
  structure_hybrid_rrf heading chunks, BM25 and hashed vectors fused with reciprocal rank fusion

The dense retriever is a deterministic hashed bag-of-words vector, not a neural
embedding. That is deliberate: the prototype has to run with no model download and no
API key, and the fusion row exists to show the mechanism, not a model result. Swapping
in a real embedding model means replacing one class.
"""

import hashlib
import math
import re
from collections import Counter

from retrieval.corpus import fixed_chunks, load_documents, structure_chunks

STOPWORDS = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are",
             "be", "by", "with", "at", "as", "it", "that", "this", "from", "must", "may"}
DIM = 512


def terms(text):
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if t not in STOPWORDS]


class BM25:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.counts = [Counter(terms(c["text"])) for c in chunks]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.avg = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.df = Counter()
        for counts in self.counts:
            self.df.update(set(counts))

    def _idf(self, term):
        total = len(self.chunks)
        df = self.df.get(term, 0)
        return math.log(1 + (total - df + 0.5) / (df + 0.5))

    def search(self, query, k):
        q = terms(query)
        scored = []
        for i, counts in enumerate(self.counts):
            score = 0.0
            for term in q:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / (self.avg or 1))
                score += self._idf(term) * (tf * (self.k1 + 1)) / (tf + norm)
            if score > 0:
                scored.append((score, i))
        scored.sort(key=lambda p: (-p[0], p[1]))
        return [self.chunks[i] for _, i in scored[:k]]


class HashedVectors:
    """Deterministic hashed term vectors with cosine similarity."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.vectors = [self._vector(c["text"]) for c in chunks]

    def _vector(self, text):
        vec = [0.0] * DIM
        for term, tf in Counter(terms(text)).items():
            bucket = int(hashlib.md5(term.encode()).hexdigest(), 16) % DIM
            vec[bucket] += 1.0 + math.log(tf)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def search(self, query, k):
        qv = self._vector(query)
        scored = []
        for i, vec in enumerate(self.vectors):
            score = sum(a * b for a, b in zip(qv, vec))
            if score > 0:
                scored.append((score, i))
        scored.sort(key=lambda p: (-p[0], p[1]))
        return [self.chunks[i] for _, i in scored[:k]]


class HybridRRF:
    def __init__(self, retrievers, rrf_k=60):
        self.retrievers = retrievers
        self.rrf_k = rrf_k
        self.chunks = retrievers[0].chunks

    def search(self, query, k):
        scores, by_id = {}, {}
        for retriever in self.retrievers:
            for rank, hit in enumerate(retriever.search(query, max(k * 4, 20)), start=1):
                cid = hit["chunk_id"]
                by_id[cid] = hit
                scores[cid] = scores.get(cid, 0.0) + 1.0 / (self.rrf_k + rank)
        ordered = sorted(scores.items(), key=lambda p: (-p[1], p[0]))
        return [by_id[cid] for cid, _ in ordered[:k]]


def build_pipelines(docs_dir=None):
    docs = load_documents(docs_dir) if docs_dir else load_documents()
    fixed = fixed_chunks(docs)
    structured = structure_chunks(docs)
    return {
        "fixed_lexical": BM25(fixed),
        "structure_lexical": BM25(structured),
        "structure_dense": HashedVectors(structured),
        "structure_hybrid_rrf": HybridRRF([BM25(structured), HashedVectors(structured)]),
    }
