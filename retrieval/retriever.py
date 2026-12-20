"""Hybrid dense/keyword retrieval with a calibrated distance abstention gate."""

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import EMBEDDING_PROVIDER, RETRIEVAL_EVAL_REPORT
from retrieval.embeddings import embed_queries, get_collection

_STOPWORDS = set("yang dan di ke dari untuk dengan apa bagaimana apakah atau itu ini pada dalam agar bisa oleh saat jika tidak juga the a an of to for and or is are was were what how does do it this that".split())
_TOKEN = re.compile(r"[\wÀ-ÿ]+", re.UNICODE)


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN.findall(text) if len(token) > 1 and token.lower() not in _STOPWORDS]


def _bm25(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Small local BM25 ranker used as the sparse side of hybrid retrieval."""
    query_terms = _tokens(query)
    tokenized = [_tokens(document) for document in documents]
    n_docs = len(tokenized)
    if not n_docs or not query_terms:
        return [0.0] * n_docs
    lengths = [len(document) for document in tokenized]
    average_length = sum(lengths) / max(n_docs, 1)
    document_frequency: Counter[str] = Counter()
    frequencies: list[Counter[str]] = []
    for document in tokenized:
        freq = Counter(document)
        frequencies.append(freq)
        document_frequency.update(freq.keys())

    scores: list[float] = []
    for freq, length in zip(frequencies, lengths):
        score = 0.0
        for term in query_terms:
            term_freq = freq.get(term, 0)
            if not term_freq:
                continue
            df = document_frequency[term]
            idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            denominator = term_freq + k1 * (1 - b + b * length / max(average_length, 1))
            score += idf * term_freq * (k1 + 1) / denominator
        scores.append(score)
    return scores


def _has_rare_term_match(query: str, documents: list[str]) -> bool:
    """Allow a precise lexical match to rescue a semantically distant query."""
    terms = {term for term in _tokens(query) if len(term) >= 4}
    if not terms or not documents:
        return False
    token_sets = [set(_tokens(document)) for document in documents]
    maximum_df = max(3, int(len(documents) * 0.12))
    for term in terms:
        df = sum(term in tokens for tokens in token_sets)
        if 0 < df <= maximum_df and any(term in tokens for tokens in token_sets):
            return True
    return False


def _distance_threshold(provider: str) -> float | None:
    report_path = Path(RETRIEVAL_EVAL_REPORT)
    if not report_path.is_absolute():
        report_path = ROOT / report_path
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        value = report.get("providers", {}).get(provider, {}).get("distance_threshold")
        return float(value) if value is not None else None
    except (OSError, ValueError, TypeError):
        return None


def get_relevant_chunks(
    query: str,
    n_results: int = 5,
    embedding_provider: str | None = None,
    metadata_filter: dict | None = None,
    apply_threshold: bool = True,
) -> list[dict]:
    provider = (embedding_provider or EMBEDDING_PROVIDER).strip().lower()
    collection = get_collection(provider)
    total = collection.count()
    if total == 0:
        return []

    limit = min(max(n_results * 4, 20), total)
    query_args = {"n_results": limit, "include": ["documents", "metadatas", "distances"]}
    if metadata_filter:
        query_args["where"] = metadata_filter
    if provider == "e5":
        query_args["query_embeddings"] = embed_queries([query])[0]
    else:
        query_args["query_texts"] = [query]

    dense = collection.query(**query_args)
    dense_docs = dense.get("documents", [[]])[0] or []
    dense_ids = dense.get("ids", [[]])[0] or []
    dense_meta = dense.get("metadatas", [[]])[0] or []
    dense_distances = dense.get("distances", [[]])[0] or []
    if not dense_docs:
        return []

    best_distance = min(float(distance) for distance in dense_distances)
    threshold = _distance_threshold(provider) if apply_threshold else None

    all_rows = collection.get(where=metadata_filter, include=["documents", "metadatas"]) if metadata_filter else collection.get(include=["documents", "metadatas"])
    all_docs = all_rows.get("documents") or []
    all_ids = all_rows.get("ids") or []
    all_meta = all_rows.get("metadatas") or []
    lexical_scores = _bm25(query, all_docs)
    lexical_order = sorted(range(len(lexical_scores)), key=lexical_scores.__getitem__, reverse=True)
    if apply_threshold and (threshold is None or (best_distance > threshold and not _has_rare_term_match(query, all_docs))):
        return []
    dense_rank = {record_id: rank for rank, record_id in enumerate(dense_ids, start=1)}
    lexical_rank: dict[str, int] = {}
    for rank, index in enumerate((i for i in lexical_order if lexical_scores[i] > 0), start=1):
        if rank > limit:
            break
        lexical_rank[all_ids[index]] = rank
    all_docs_by_id = dict(zip(all_ids, all_docs))
    all_meta_by_id = dict(zip(all_ids, all_meta))
    distance_by_id = dict(zip(dense_ids, dense_distances))
    candidate_ids = set(dense_rank) | set(lexical_rank)

    def reciprocal_rank(record_id: str) -> float:
        return (1 / (60 + dense_rank[record_id]) if record_id in dense_rank else 0) + (
            1 / (60 + lexical_rank[record_id]) if record_id in lexical_rank else 0
        )

    ordered_ids = sorted(candidate_ids, key=lambda record_id: (-reciprocal_rank(record_id), distance_by_id.get(record_id, float("inf"))))
    results = []
    citation_numbers: dict[tuple, str] = {}
    for record_id in ordered_ids[:n_results]:
        metadata = all_meta_by_id.get(record_id) or {}
        reference_key = (
            metadata.get("source_id") or metadata.get("source_file"),
            metadata.get("page") or metadata.get("page_label"),
            metadata.get("url"),
        )
        if reference_key not in citation_numbers:
            citation_numbers[reference_key] = str(len(citation_numbers) + 1)
        results.append({
            "id": record_id,
            "content": all_docs_by_id[record_id],
            "metadata": metadata,
            "distance": float(distance_by_id.get(record_id, float("inf"))),
            "best_dense_distance": best_distance,
            "hybrid_score": reciprocal_rank(record_id),
            "citation_id": citation_numbers[reference_key],
        })
    return results


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: uv run python -m retrieval.retriever <query>")
        raise SystemExit(1)
    query = " ".join(sys.argv[1:])
    results = get_relevant_chunks(query)
    print(f"Query: {query}\nFound {len(results)} relevant chunks:\n")
    for chunk in results:
        meta = chunk["metadata"]
        print(f"--- [{chunk['citation_id']}] {meta.get('reference_title') or meta.get('title')} · {meta.get('page_label')} · distance {chunk['distance']:.4f} ---")
        print(chunk["content"][:240] + "…\n")
