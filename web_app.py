"""Local web interface for Coffee AI Assistant."""

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import chromadb
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
KNOWLEDGE_DIR = ROOT / "data" / "knowledge"
UPLOAD_DIR = ROOT / "data" / "uploads"
MAX_UPLOAD_BYTES = 30 * 1024 * 1024

if str(ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(ROOT))

from config import EMBEDDING_PROVIDER, GROQ_API_KEY, WEB_HOST, WEB_PORT
from retrieval.embeddings import get_collection
import chat_store

logger = logging.getLogger("coffee_ai.web")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class RenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=80)


class PinRequest(BaseModel):
    pinned: bool


def _collection(provider: str | None = None):
    return get_collection(provider or EMBEDDING_PROVIDER)


def _index_curated_corpus() -> None:
    from ingestion.ingest import ingest_document

    collection = _collection()
    indexed: dict[str, str] = {}
    if collection.count():
        rows = collection.get(include=["metadatas"])
        for metadata in rows.get("metadatas") or []:
            if metadata and metadata.get("source_file"):
                indexed[metadata["source_file"]] = (metadata.get("content_hash", ""), metadata.get("ingestion_version", ""))

    for document in sorted(KNOWLEDGE_DIR.glob("*.md")):
        import hashlib

        fingerprint = hashlib.sha256(document.read_bytes()).hexdigest()[:16]
        if indexed.get(document.name) != (fingerprint, "paragraph-v2"):
            ingest_document(document)


@asynccontextmanager
async def lifespan(app: FastAPI):
    chat_store.init_store()
    try:
        _index_curated_corpus()
    except Exception:
        logger.exception("Could not index bundled coffee reference notes")
    yield


app = FastAPI(title="Coffee AI", version="0.2.0", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
def health():
    try:
        collection = _collection()
        chunks = collection.count()
    except Exception:
        chunks = 0
    return {"status": "ok", "chunks": chunks, "model_ready": bool(GROQ_API_KEY)}


@app.get("/api/conversations")
def conversations():
    return {"conversations": chat_store.list_conversations()}


@app.post("/api/conversations")
def create_conversation():
    return chat_store.new_conversation()


@app.patch("/api/conversations/{conversation_id}")
def rename_chat(conversation_id: str, request: RenameRequest):
    try:
        if not chat_store.rename_conversation(conversation_id, request.title):
            raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan.")
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return chat_store.get_conversation(conversation_id)


@app.put("/api/conversations/{conversation_id}/pin")
def pin_chat(conversation_id: str, request: PinRequest):
    if not chat_store.set_pinned(conversation_id, request.pinned):
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan.")
    return chat_store.get_conversation(conversation_id)


@app.delete("/api/conversations/{conversation_id}")
def delete_chat(conversation_id: str):
    if not chat_store.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan.")
    return {"deleted": True, "id": conversation_id}


@app.get("/api/conversations/{conversation_id}")
def conversation(conversation_id: str):
    result = chat_store.get_conversation(conversation_id)
    if not result:
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan.")
    return result


def _answer(question: str):
    from rag.generator import generate_answer
    from retrieval.retriever import get_relevant_chunks
    import re

    from retrieval.typos import correct_typos
    normalized_question, corrections = correct_typos(question)
    chunks = get_relevant_chunks(normalized_question, n_results=5)
    if not chunks:
        note = ""
        if corrections:
            note = "Aku membaca typo sebagai: " + ", ".join(f"{old} → {new}" for old, new in corrections) + ".\n\n"
        return {"answer": note + "Aku belum menemukan sumber yang cukup untuk menjawab pertanyaan itu.", "sources": [], "corrections": corrections}
    answer = generate_answer(normalized_question, chunks)
    valid = {str(chunk["citation_id"]) for chunk in chunks}
    mentioned = {number for match in re.findall(r"\[\[?(\d+(?:\s*,\s*\d+)*)\]\]?", answer or "") for number in re.findall(r"\d+", match)}
    # Refuse model-generated or missing citations rather than presenting unsupported prose.
    if not mentioned or not mentioned.issubset(valid):
        return {"answer": "Aku belum bisa memberi jawaban yang didukung sitasi valid dari sumber yang ditemukan. Coba tanyakan lebih spesifik.", "sources": []}
    sources = []
    by_id = {}
    for chunk in chunks:
        cid = str(chunk["citation_id"])
        if cid not in mentioned or cid in by_id:
            continue
        metadata = chunk.get("metadata") or {}
        source = {
            "citation_id": cid, "citation_ids": [cid],
            "title": metadata.get("title") or metadata.get("source_file") or "Sumber kopi",
            "reference_title": metadata.get("reference_title") or metadata.get("title") or "Sumber kopi",
            "author": metadata.get("author", ""), "year": metadata.get("year", ""),
            "publisher": metadata.get("publisher", ""),
            "page_label": metadata.get("page_label", ""), "url": metadata.get("url", ""),
            "topic": metadata.get("topic", ""), "excerpt": chunk.get("content", "")[:240],
        }
        by_id[cid] = source
        sources.append(source)
    if corrections:
        correction_note = "Aku menafsirkan typo sebagai: " + ", ".join(f"{old} → {new}" for old, new in corrections) + ".\n\n"
        answer = correction_note + answer
    return {"answer": answer, "sources": sources, "corrections": corrections}


@app.post("/api/chat")
def chat(request: ChatRequest):
    question = request.message.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Tulis pertanyaan terlebih dahulu.")
    if not GROQ_API_KEY:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY belum diatur di file .env.")
    try:
        return _answer(question)
    except Exception:
        logger.exception("Chat request failed")
        raise HTTPException(status_code=502, detail="Jawaban belum bisa dibuat. Coba lagi sebentar.")


@app.post("/api/conversations/{conversation_id}/chat")
def conversation_chat(conversation_id: str, request: ChatRequest):
    question = request.message.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Tulis pertanyaan terlebih dahulu.")
    if not GROQ_API_KEY:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY belum diatur di file .env.")
    title = chat_store.add_user_message(conversation_id, question)
    if title is None:
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan.")
    title = chat_store.set_automatic_title(conversation_id, question)
    try:
        result = _answer(question)
        chat_store.add_assistant_message(conversation_id, result["answer"], result["sources"])
        return {**result, "conversation_id": conversation_id, "title": title}
    except Exception:
        logger.exception("Chat request failed")
        raise HTTPException(status_code=502, detail="Jawaban belum bisa dibuat. Coba lagi sebentar.")


@app.get("/api/admin/sources")
def admin_sources():
    try:
        collection = _collection()
        rows = collection.get(include=["metadatas"])
    except Exception:
        return {"chunks": 0, "sources": []}

    grouped: dict[str, dict] = {}
    for metadata in rows.get("metadatas") or []:
        if not metadata:
            continue
        source_key = metadata.get("source_file") or metadata.get("source") or "unknown"
        filename = metadata.get("display_name") or Path(source_key).name
        item = grouped.setdefault(source_key, {
            "filename": filename,
            "title": metadata.get("title") or filename,
            "reference_title": metadata.get("reference_title") or metadata.get("title") or filename,
            "author": metadata.get("author", ""),
            "year": metadata.get("year", ""),
            "publisher": metadata.get("publisher", ""),
            "url": metadata.get("url", ""),
            "topic": metadata.get("topic", ""),
            "license": metadata.get("license", ""),
            "chunks": 0,
            "pages": set(),
            "kind": "Referensi ringkas" if Path(filename).suffix.lower() == ".md" and not source_key.startswith("upload::") else "Dokumen unggahan",
        })
        item["chunks"] += 1
        if metadata.get("page"):
            item["pages"].add(int(metadata["page"]))

    sources = []
    for item in grouped.values():
        item["pages"] = len(item.pop("pages"))
        sources.append(item)
    sources.sort(key=lambda item: (item["kind"] != "Referensi ringkas", item["title"].casefold()))
    return {"chunks": collection.count(), "sources": sources}


@app.post("/api/admin/upload")
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(""),
    author: str = Form(""),
    year: str = Form(""),
    publisher: str = Form(""),
    url: str = Form(""),
):
    original_name = Path(file.filename or "dokumen").name
    extension = Path(original_name).suffix.lower()
    if extension not in {".pdf", ".md", ".markdown", ".txt"}:
        raise HTTPException(status_code=415, detail="Format yang didukung: PDF, Markdown, dan TXT.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="File kosong.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Ukuran file maksimum 30 MB.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    saved_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{extension}"
    saved_path.write_bytes(content)
    try:
        from ingestion.ingest import ingest_document

        result = ingest_document(saved_path, {
            "original_name": original_name,
            "source_key": f"upload::{original_name}",
            "title": title.strip() or Path(original_name).stem.replace("_", " ").replace("-", " ").title(),
            "author": author.strip(),
            "year": year.strip(),
            "publisher": publisher.strip(),
            "url": url.strip(),
            "license": "Lihat lisensi pada sumber yang diunggah.",
            "topic": "Dokumen unggahan",
            "source_id": uuid.uuid4().hex[:12],
        })
    except Exception:
        saved_path.unlink(missing_ok=True)
        logger.exception("Could not ingest uploaded document")
        raise HTTPException(status_code=422, detail="Dokumen tidak dapat dibaca atau diindeks.")
    return {"message": "Dokumen berhasil ditambahkan ke basis pengetahuan.", **result}


if __name__ == "__main__":
    uvicorn.run(app, host=WEB_HOST, port=WEB_PORT, reload=False)
