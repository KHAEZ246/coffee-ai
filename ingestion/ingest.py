"""Ingest PDFs and curated Markdown into Chroma with traceable source metadata."""

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import CHUNK_OVERLAP, CHUNK_SIZE, EMBEDDING_PROVIDER
from retrieval.embeddings import embed_passages, get_collection


def _split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Keep sections and paragraphs together; split long paragraphs at sentences."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = [re.sub(r"\s+", " ", block).strip() for block in re.split(r"\n\s*\n|(?=^#{1,6}\s)", text, flags=re.MULTILINE)]
    blocks = [block for block in blocks if block]
    chunks: list[str] = []
    current = ""
    for block in blocks:
        if current and len(current) + len(block) + 1 > chunk_size:
            chunks.append(current.strip())
            tail = current[-overlap:].strip() if overlap else ""
            current = f"{tail} {block}".strip()
        else:
            current = f"{current} {block}".strip()

        if len(current) > chunk_size:
            sentences = re.split(r"(?<=[.!?])\s+", current)
            current = ""
            for sentence in sentences:
                if current and len(current) + len(sentence) + 1 > chunk_size:
                    chunks.append(current.strip())
                    tail = current[-overlap:].strip() if overlap else ""
                    current = f"{tail} {sentence}".strip()
                else:
                    current = f"{current} {sentence}".strip()
                while len(current) > chunk_size:
                    cut = current.rfind(" ", 0, chunk_size)
                    cut = cut if cut > 0 else chunk_size
                    chunks.append(current[:cut].strip())
                    tail = current[max(0, cut - overlap):cut].strip() if overlap else ""
                    current = f"{tail} {current[cut:].strip()}".strip()
    if current:
        chunks.append(current)
    return [chunk for chunk in chunks if chunk]


def _read_markdown(path: Path) -> tuple[str, dict[str, str]]:
    text = path.read_text(encoding="utf-8")
    metadata: dict[str, str] = {}
    if text.startswith("---\n"):
        _, frontmatter, body = text.split("---\n", 2)
        text = body
        for line in frontmatter.splitlines():
            key, separator, value = line.partition(":")
            if separator:
                metadata[key.strip()] = value.strip().strip('"\'')
    return text, metadata


def _source_metadata(path: Path, provided: dict[str, Any] | None, frontmatter: dict[str, str]) -> dict[str, str]:
    values: dict[str, Any] = dict(frontmatter)
    for key, value in (provided or {}).items():
        if value is not None and str(value).strip():
            values[key] = value
    title = str(values.get("title") or path.stem.replace("_", " ").replace("-", " ").title())
    meta = {
        "source_file": str(values.get("source_key") or path.name),
        "display_name": str(values.get("original_name") or path.name),
        "source": str(path),
        "title": title,
        "reference_title": str(values.get("reference_title") or title),
        "author": str(values.get("author") or "Tidak dicantumkan"),
        "year": str(values.get("year") or "n.d."),
        "publisher": str(values.get("publisher") or "Tidak dicantumkan"),
        "url": str(values.get("url") or ""),
        "source_id": str(values.get("source_id") or hashlib.sha1(f"{path.name}:{title}".encode()).hexdigest()[:12]),
        "license": str(values.get("license") or "Hak dan izin merujuk pada penerbit sumber"),
        "topic": str(values.get("topic") or "Dokumen unggahan"),
        "reference_page_label": str(values.get("page_label") or ""),
    }
    return meta


def ingest_document(
    path: str | Path,
    metadata: dict[str, Any] | None = None,
    embedding_provider: str | None = None,
) -> dict[str, Any]:
    """Index one PDF (one page at a time) or curated Markdown document."""
    document_path = Path(path).resolve()
    if not document_path.is_file():
        raise FileNotFoundError(f"File tidak ditemukan: {document_path.name}")

    frontmatter: dict[str, str] = {}
    page_texts: list[tuple[int | None, str]]
    if document_path.suffix.lower() == ".pdf":
        reader = PdfReader(str(document_path))
        page_texts = [(page_number, page.extract_text() or "") for page_number, page in enumerate(reader.pages, start=1)]
    elif document_path.suffix.lower() in {".md", ".markdown", ".txt"}:
        text, frontmatter = _read_markdown(document_path) if document_path.suffix.lower() in {".md", ".markdown"} else (document_path.read_text(encoding="utf-8"), {})
        page_texts = [(None, text)]
    else:
        raise ValueError("Format belum didukung. Gunakan PDF, Markdown, atau TXT.")

    source_meta = _source_metadata(document_path, metadata, frontmatter)
    records: list[tuple[str, str, dict[str, str]]] = []
    document_hash = hashlib.sha256(document_path.read_bytes()).hexdigest()[:16]
    source_meta["content_hash"] = document_hash
    for page_number, page_text in page_texts:
        for chunk_number, chunk in enumerate(_split_text(page_text)):
            chunk_meta = dict(source_meta)
            chunk_meta["page"] = str(page_number) if page_number is not None else ""
            chunk_meta["page_label"] = f"Halaman {page_number}" if page_number is not None else (source_meta["reference_page_label"] or "Dokumen web ringkas")
            chunk_meta["chunk_index"] = str(chunk_number)
            chunk_meta["ingestion_version"] = "paragraph-v2"
            record_id = f"{source_meta['source_id']}_{document_hash}_{page_number or 'md'}_{chunk_number}"
            records.append((record_id, chunk, chunk_meta))

    if not records:
        raise ValueError("Dokumen tidak berisi teks yang bisa diindeks.")

    provider = (embedding_provider or EMBEDDING_PROVIDER).strip().lower()
    collection = get_collection(provider)
    # Replace a previous version only after the new embeddings are ready to write.
    try:
        previous = collection.get(where={"source_file": source_meta["source_file"]}, include=["metadatas"])
        previous_ids = previous.get("ids") or []
    except Exception:
        previous_ids = []

    payload = {
        "ids": [record[0] for record in records],
        "documents": [record[1] for record in records],
        "metadatas": [record[2] for record in records],
    }
    if provider == "e5":
        payload["embeddings"] = embed_passages([record[1] for record in records])
    elif provider != "chroma":
        raise ValueError(f"Unknown embedding provider: {provider}")

    if payload:
        collection.upsert(
            **payload,
        )
    replaced_ids = [record_id for record_id in previous_ids if record_id not in payload["ids"]]
    if replaced_ids:
        collection.delete(ids=replaced_ids)
    return {"filename": document_path.name, "title": source_meta["title"], "chunks": len(records), "pages": len(page_texts), "embedding_provider": provider}


def ingest_pdf(pdf_path: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    return ingest_document(pdf_path, metadata)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: uv run python -m ingestion.ingest <file.pdf|file.md>")
        raise SystemExit(1)
    result = ingest_document(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
