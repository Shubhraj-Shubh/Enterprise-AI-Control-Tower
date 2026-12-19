"""Runs every retriever over the golden set and prints the table.

The numbers are computed from the run: each retriever returns chunks, each chunk is
scored against the labelled evidence text, and the metrics are averaged over the
questions. Nothing is typed by hand.

Recall is reported at 1, 3 and 5 because on a corpus this small recall@5 saturates:
almost any retriever that finds the right document puts the right chunk in the top
five. Recall@1 and MRR are the columns that separate the retrievers here.
"""

from pathlib import Path

from retrieval.golden import is_relevant, load_golden
from retrieval.index import build_pipelines
from retrieval.metrics import mean, precision_at_k, recall_at_k, reciprocal_rank

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "golden_set.jsonl"
KS = (1, 3, 5)


def evaluate(golden_path=GOLDEN, ks=KS):
    all_cases = load_golden(str(golden_path))
    cases = [c for c in all_cases if c.get("answerable", True) and c["evidence"]]
    pipelines = build_pipelines()
    results = []
    for name, retriever in pipelines.items():
        rows = []
        for case in cases:
            hits = retriever.search(case["question"], max(ks))
            ranked = [h["chunk_id"] for h in hits]
            relevant = [h["chunk_id"] for h in hits if is_relevant(h["text"], case["evidence"])]
            row = {"mrr": reciprocal_rank(ranked, relevant)}
            for k in ks:
                row[f"r{k}"] = recall_at_k(ranked, relevant, k)
            row["p5"] = precision_at_k(ranked, relevant, max(ks))
            rows.append(row)
        result = {"pipeline": name, "chunks": len(retriever.chunks), "questions": len(rows)}
        for k in ks:
            result[f"recall@{k}"] = round(mean(r[f"r{k}"] for r in rows), 3)
        result["precision@5"] = round(mean(r["p5"] for r in rows), 3)
        result["mrr"] = round(mean(r["mrr"] for r in rows), 3)
        results.append(result)
    return results, len(cases), len(all_cases) - len(cases)


def table(results, ks=KS):
    head = "| Retriever | " + " | ".join(f"Recall@{k}" for k in ks) + " | Precision@5 | MRR | Chunks |"
    sep = "| --- |" + " --- |" * (len(ks) + 3)
    lines = [head, sep]
    for r in results:
        cells = [f"{r[f'recall@{k}']:.3f}" for k in ks]
        lines.append(f"| {r['pipeline']} | " + " | ".join(cells) +
                     f" | {r['precision@5']:.3f} | {r['mrr']:.3f} | {r['chunks']} |")
    return "\n".join(lines)


def main():
    results, scored, skipped = evaluate()
    print(table(results))
    print(f"\n{scored} answerable questions scored, {skipped} unanswerable question excluded.")
    print("Precision@5 is capped at 1/5 by the labels: one relevant chunk per question.")


if __name__ == "__main__":
    main()
