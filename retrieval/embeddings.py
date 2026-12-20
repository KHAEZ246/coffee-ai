"""Explicitly named embedding providers used by ingestion and retrieval."""

from functools import lru_cache

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from config import CHROMA_COLLECTION, CHROMA_E5_COLLECTION, E5_MODEL_NAME


@lru_cache(maxsize=1)
def _e5_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(E5_MODEL_NAME, device="cpu")


def collection_name(provider: str) -> str:
    provider = provider.strip().lower()
    if provider == "chroma":
        return CHROMA_COLLECTION
    if provider == "e5":
        return CHROMA_E5_COLLECTION
    raise ValueError(f"Unknown embedding provider: {provider}")


def get_collection(provider: str = "chroma"):
    client = chromadb.PersistentClient(path=__import__("config").CHROMA_PERSIST_DIR)
    provider = provider.strip().lower()
    if provider == "chroma":
        return client.get_or_create_collection(
            name=CHROMA_COLLECTION,
            embedding_function=DefaultEmbeddingFunction(),
            metadata={"embedding_model": "all-MiniLM-L6-v2", "embedding_provider": "chroma-default", "hnsw:space": "l2"},
        )
    if provider == "e5":
        return client.get_or_create_collection(
            name=CHROMA_E5_COLLECTION,
            embedding_function=None,
            metadata={"embedding_model": E5_MODEL_NAME, "embedding_provider": "sentence-transformers", "hnsw:space": "cosine"},
        )
    raise ValueError(f"Unknown embedding provider: {provider}")


def embed_passages(texts: list[str]) -> list[list[float]]:
    model = _e5_model()
    prepared = [f"passage: {text}" for text in texts]
    vectors = model.encode(prepared, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False, batch_size=32)
    return vectors.tolist()


def embed_queries(queries: list[str]) -> list[list[float]]:
    model = _e5_model()
    prepared = [f"query: {query}" for query in queries]
    vectors = model.encode(prepared, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False, batch_size=32)
    return vectors.tolist()
