"""SQLite-backed local conversation history and simple topic-based titles."""
import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATABASE_PATH = Path(__import__("os").getenv("CHAT_DATABASE_PATH", ROOT / "data" / "coffee_chats.sqlite3"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


def init_store() -> None:
    with _connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                pinned INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                sources_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS messages_by_conversation ON messages(conversation_id, id);
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(conversations)")}
        if "pinned" not in columns:
            db.execute("ALTER TABLE conversations ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
        # Convert old question-as-title labels to short topic labels once; keep custom names.
        rows = db.execute("""
            SELECT c.id,c.title,(SELECT content FROM messages m WHERE m.conversation_id=c.id AND m.role='user' ORDER BY m.id LIMIT 1) AS first_message
            FROM conversations c
        """).fetchall()
        for row in rows:
            first = re.sub(r"\s+", " ", (row["first_message"] or "")).strip()
            legacy = " ".join(first.split(" ")[:8])
            if len(first.split(" ")) > 8:
                legacy += "…"
            if len(legacy) > 58:
                legacy = legacy[:57].rsplit(" ",1)[0].rstrip(" ,:;-") + "…"
            if row["first_message"] and row["title"] in {first,legacy,"Chat baru"}:
                db.execute("UPDATE conversations SET title=? WHERE id=?",(automatic_title(first),row["id"]))


def new_conversation() -> dict[str, Any]:
    init_store()
    now, conversation_id = _now(), uuid.uuid4().hex
    with _connect() as db:
        db.execute("INSERT INTO conversations(id,title,created_at,updated_at,pinned) VALUES(?,?,?,?,0)", (conversation_id,"Chat baru",now,now))
    return {"id":conversation_id,"title":"Chat baru","created_at":now,"updated_at":now,"pinned":False}


def list_conversations() -> list[dict[str, Any]]:
    init_store()
    with _connect() as db:
        rows = db.execute("""
            SELECT c.id,c.title,c.created_at,c.updated_at,c.pinned,
              (SELECT content FROM messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) AS preview
            FROM conversations c ORDER BY c.pinned DESC,c.updated_at DESC
        """).fetchall()
    return [{**dict(row),"pinned":bool(row["pinned"])} for row in rows]


def get_conversation(conversation_id: str) -> dict[str, Any] | None:
    init_store()
    with _connect() as db:
        conversation = db.execute("SELECT id,title,created_at,updated_at,pinned FROM conversations WHERE id=?",(conversation_id,)).fetchone()
        if not conversation:
            return None
        messages = db.execute("SELECT id,role,content,sources_json,created_at FROM messages WHERE conversation_id=? ORDER BY id",(conversation_id,)).fetchall()
    return {**dict(conversation),"pinned":bool(conversation["pinned"]),"messages":[{"id":row["id"],"role":row["role"],"content":row["content"],"sources":json.loads(row["sources_json"]),"created_at":row["created_at"]} for row in messages]}


def automatic_title(question: str) -> str:
    """Choose a compact topic label; never copy the user's first message verbatim."""
    text = question.casefold()
    topics = [
        (("espresso", "portafilter", "shot", "crema", "dial in"), "Eksplorasi espresso"),
        (("simpan", "penyimpanan", "segar", "stale", "kemasan"), "Kesegaran & penyimpanan"),
        (("seduh", "brew", "rasio", "suhu", "air", "filter", "pour over", "v60"), "Teknik menyeduh kopi"),
        (("giling", "gilingan", "grinder", "bubuk", "particle"), "Gilingan & ekstraksi"),
        (("natural", "washed", "honey", "pascapanen", "fermentasi", "proses"), "Proses pascapanen"),
        (("arabika", "arabica", "robusta", "varietas", "spesies", "kultivar", "geisha"), "Biji & varietas kopi"),
        (("panen", "kebun", "tanam", "rust", "karat", "iklim", "petani"), "Budidaya & panen"),
        (("rasa", "aroma", "sensori", "flavor", "cupping"), "Rasa & aroma kopi"),
        (("kafein", "kesehatan", "decaf", "dekafein"), "Kafein & dekafeinasi"),
        (("aman", "jamur", "keamanan", "ochratoxin", "aflatoksin"), "Mutu & keamanan kopi"),
    ]
    for words, title in topics:
        if any(word in text for word in words):
            return title
    return "Mengenal kopi"


def add_user_message(conversation_id: str, content: str) -> str | None:
    init_store()
    now = _now()
    with _connect() as db:
        exists = db.execute("SELECT 1 FROM conversations WHERE id=?",(conversation_id,)).fetchone()
        if not exists:
            return None
        db.execute("INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?, 'user', ?, ?)",(conversation_id,content,now))
        db.execute("UPDATE conversations SET updated_at=? WHERE id=?",(now,conversation_id))
    return "Chat baru"


def set_automatic_title(conversation_id: str, question: str) -> str:
    title = automatic_title(question)
    with _connect() as db:
        db.execute("UPDATE conversations SET title=?,updated_at=? WHERE id=? AND title='Chat baru'",(title,_now(),conversation_id))
    return title


def rename_conversation(conversation_id: str, title: str) -> bool:
    title = re.sub(r"\s+", " ", title).strip()
    if not title or len(title) > 80:
        raise ValueError("Judul harus berisi 1–80 karakter.")
    with _connect() as db:
        cursor = db.execute("UPDATE conversations SET title=?,updated_at=? WHERE id=?",(title,_now(),conversation_id))
        return cursor.rowcount > 0


def set_pinned(conversation_id: str, pinned: bool) -> bool:
    with _connect() as db:
        cursor = db.execute("UPDATE conversations SET pinned=?,updated_at=? WHERE id=?",(int(pinned),_now(),conversation_id))
        return cursor.rowcount > 0


def delete_conversation(conversation_id: str) -> bool:
    with _connect() as db:
        cursor = db.execute("DELETE FROM conversations WHERE id=?",(conversation_id,))
        return cursor.rowcount > 0


def add_assistant_message(conversation_id: str, content: str, sources: list[dict[str, Any]]) -> None:
    with _connect() as db:
        db.execute("INSERT INTO messages(conversation_id,role,content,sources_json,created_at) VALUES(?, 'assistant', ?, ?, ?)",(conversation_id,content,json.dumps(sources,ensure_ascii=False),_now()))
        db.execute("UPDATE conversations SET updated_at=? WHERE id=?",(_now(),conversation_id))
