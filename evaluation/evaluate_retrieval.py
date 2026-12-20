"""Evaluate retrieval providers against the labeled coffee benchmark."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import EMBEDDING_PROVIDER
from ingestion.ingest import ingest_document
from retrieval.embeddings import get_collection
from retrieval.retriever import get_relevant_chunks

BENCHMARK = ROOT / "evaluation" / "coffee_retrieval_benchmark.json"
REPORT = ROOT / "data" / "retrieval_eval_report.json"

def main():
    questions = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    for provider in ("chroma", "e5"):
        collection = get_collection(provider)
        # Ingest same source set into isolated collections, keeping IDs/content/metadata identical.
        indexed = {}
        if collection.count():
            rows = collection.get(include=["metadatas"])
            for meta in rows.get("metadatas") or []:
                if meta and meta.get("source_file"):
                    indexed[meta["source_file"]] = (meta.get("content_hash"), meta.get("ingestion_version"))
        for path in sorted((ROOT / "data" / "knowledge").glob("*.md")):
            import hashlib
            fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
            if indexed.get(path.name) != (fingerprint, "paragraph-v2"):
                ingest_document(path, embedding_provider=provider)

    report = {"benchmark": str(BENCHMARK.relative_to(ROOT)), "question_count": len(questions), "providers": {}}
    for provider in ("chroma", "e5"):
        evaluations = []
        for item in questions:
            chunks = get_relevant_chunks(item["question"], n_results=5, embedding_provider=provider, apply_threshold=False)
            expected = set(item["expected_source_ids"])
            retrieved = [((chunk.get("metadata") or {}).get("source_id"), float(chunk.get("distance", math.inf))) for chunk in chunks]
            hits = [i + 1 for i, (source_id, _) in enumerate(retrieved) if source_id in expected]
            evaluations.append({"id": item["id"], "expected": sorted(expected), "retrieved": [source_id for source_id, _ in retrieved], "distances": [distance if math.isfinite(distance) else None for _, distance in retrieved], "best_dense_distance": chunks[0]["best_dense_distance"] if chunks else None, "hit_rank": min(hits) if hits else None})
        answerable = [row for row in evaluations if row["expected"]]
        negatives = [row for row in evaluations if not row["expected"]]
        hitrate = sum(row["hit_rank"] is not None for row in answerable) / max(1, len(answerable))
        mrr = sum(1 / row["hit_rank"] for row in answerable if row["hit_rank"]) / max(1, len(answerable))
        precisions = []
        for row in answerable:
            relevant = sum(source_id in row["expected"] for source_id in row["retrieved"])
            precisions.append(relevant / max(1, len(row["retrieved"])))
        thresholds = sorted({row["best_dense_distance"] for row in evaluations if row["best_dense_distance"] is not None and math.isfinite(row["best_dense_distance"])})
        thresholds = [0.0] + thresholds + ([thresholds[-1] + 1e-6] if thresholds else [1.0])
        best = (0.0, None)
        for threshold in thresholds:
            tp = fp = fn = 0
            for row in evaluations:
                predicted = bool(row["best_dense_distance"] is not None and row["best_dense_distance"] <= threshold)
                actual = bool(row["expected"])
                tp += predicted and actual
                fp += predicted and not actual
                fn += (not predicted) and actual
            f1 = 2 * tp / max(1, 2 * tp + fp + fn)
            if f1 > best[0]: best = (f1, threshold)
        report["providers"][provider] = {
            "collection": get_collection(provider).name,
            "distance_threshold": best[1],
            "threshold_f1_on_benchmark": best[0],
            "answerable_questions": len(answerable), "unanswerable_questions": len(negatives),
            "hit_rate_at_5": round(hitrate, 4), "mean_reciprocal_rank": round(mrr, 4),
            "mean_id_precision_at_5": round(sum(precisions) / max(1, len(precisions)), 4),
            "questions": evaluations,
        }
        print(f"{provider}: hit@5={hitrate:.3f}, MRR={mrr:.3f}, ID-P@5={sum(precisions)/max(1,len(precisions)):.3f}, abstention F1={best[0]:.3f}, threshold={best[1]}")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Report: {REPORT}")

if __name__ == "__main__": main()
