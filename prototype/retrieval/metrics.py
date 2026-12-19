"""Retrieval metrics for rag_guide.

Pure functions with no third-party imports, so every number under results/ can be
recomputed and unit-tested without loading a model or a vector store.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence


def recall_at_k(ranked: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """Share of the labelled relevant chunks that appear in the top k."""
    relevant = set(relevant)
    if not relevant or k <= 0:
        return 0.0
    return len(set(ranked[:k]) & relevant) / len(relevant)


def precision_at_k(ranked: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """Share of the top k that is relevant.

    The denominator is k, not len(ranked), so a retriever that returns fewer than k
    hits is not rewarded for the short list. With one relevant chunk per question
    this metric cannot exceed 1/k.
    """
    if k <= 0:
        return 0.0
    return len(set(ranked[:k]) & set(relevant)) / k


def reciprocal_rank(ranked: Sequence[str], relevant: Iterable[str]) -> float:
    """1 / rank of the first relevant chunk, or 0 when none is retrieved."""
    relevant = set(relevant)
    for position, chunk_id in enumerate(ranked, start=1):
        if chunk_id in relevant:
            return 1.0 / position
    return 0.0


def hit_at_k(ranked: Sequence[str], relevant: Iterable[str], k: int) -> bool:
    return bool(set(ranked[:k]) & set(relevant))


def mean(values: Iterable[float]) -> float:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else 0.0


def percentile(values: Iterable[float], p: float) -> float:
    """Linear-interpolated percentile, p in 0..100."""
    values = sorted(v for v in values if v is not None)
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    rank = (len(values) - 1) * (p / 100.0)
    low = int(rank)
    high = min(low + 1, len(values) - 1)
    return values[low] + (values[high] - values[low]) * (rank - low)


def score_ranking(ranked: Sequence[str], relevant: Iterable[str], k: int) -> Dict[str, float]:
    """All per-question metrics for one ranking."""
    return {
        "recall_at_k": recall_at_k(ranked, relevant, k),
        "precision_at_k": precision_at_k(ranked, relevant, k),
        "reciprocal_rank": reciprocal_rank(ranked, relevant),
        "hit_at_k": 1.0 if hit_at_k(ranked, relevant, k) else 0.0,
    }


def summarise(per_question: List[Dict[str, float]], k: int) -> Dict[str, float]:
    """Aggregate per-question rows into one line of the results table."""
    return {
        "k": k,
        "questions": len(per_question),
        "recall_at_k": round(mean(r["recall_at_k"] for r in per_question), 3),
        "precision_at_k": round(mean(r["precision_at_k"] for r in per_question), 3),
        "mrr": round(mean(r["reciprocal_rank"] for r in per_question), 3),
        "hit_rate_at_k": round(mean(r["hit_at_k"] for r in per_question), 3),
    }
