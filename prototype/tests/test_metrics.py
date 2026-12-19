from retrieval.metrics import precision_at_k, recall_at_k, reciprocal_rank, score_ranking


def test_recall_counts_relevant_items_found():
    ranked = ["a", "b", "c"]
    assert recall_at_k(ranked, {"a"}, 1) == 1.0
    assert recall_at_k(ranked, {"b"}, 1) == 0.0
    assert recall_at_k(ranked, {"b"}, 3) == 1.0
    assert recall_at_k(ranked, {"a", "z"}, 3) == 0.5


def test_precision_divides_by_k_not_by_results():
    assert precision_at_k(["a", "b"], {"a"}, 2) == 0.5
    assert precision_at_k(["a"], {"a"}, 5) == 0.2


def test_reciprocal_rank_uses_first_hit():
    assert reciprocal_rank(["x", "a", "b"], {"a", "b"}) == 0.5
    assert reciprocal_rank(["x", "y"], {"a"}) == 0.0


def test_score_ranking_returns_all_metrics():
    scores = score_ranking(["a", "b"], {"a"}, 2)
    assert scores["recall_at_k"] == 1.0
    assert scores["precision_at_k"] == 0.5
    assert scores["reciprocal_rank"] == 1.0
    assert scores["hit_at_k"] == 1.0
