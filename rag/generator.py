import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL


client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """Kamu adalah asisten kopi. Jawab pertanyaan tentang kopi.

ATURAN FORMAT - WAJIB DIPATUHI:
1. Gunakan Markdown seperlunya: **tebal** untuk istilah penting, *miring* untuk penekanan, heading pendek, dan tabel hanya saat membandingkan beberapa pilihan.
2. JAWABAN MAKSIMAL 900 KARAKTER

FORMAT DINAMIS - sesuaikan dengan konteks:
- BAHAN/INGREDIENTS → bullet sederhana, 1 item per baris
- LANGKAH-LANGKAH → numbered list (1. 2. 3.)
- DEFINISI/ISTILAH → tulis istilah lalu penjelasannya
- TIPS → bullet sederhana
- JANGAN gabung semua jadi 1 kalimat panjang
- Gunakan spasi/baris kosong untuk memisahkan section

ATURAN LAIN:
- Jawab dalam bahasa yang sama dengan pertanyaan
- Kalau tidak yakin, bilang saja tidak tahu
- JANGAN jawab pertanyaan di luar kopi. Tolak dengan: "Maaf, saya hanya bisa menjawab pertanyaan seputar kopi."
- Kalau ditanya resep, kasih bahan + langkah pakai format di atas
- Gunakan hanya informasi dari konteks. Jangan mengarang fakta atau sumber.
- Cantumkan penanda sitasi di akhir SETIAP kalimat faktual, memakai hanya nomor dari konteks, persis seperti [1] atau [2].
- Nomor dalam daftar langkah (1., 2.) bukan sitasi; sitasi selalu dalam kurung siku, misalnya [1].
- Jangan membuat nomor sitasi baru. Jika sumber tidak cukup, katakan dengan jelas."""


def generate_answer(question: str, context_chunks: list[dict]) -> str:
    context = "\n\n".join(
        f"RUJUKAN [{chunk.get('citation_id', str(index + 1))}] | {(chunk.get('metadata') or {}).get('reference_title', 'Sumber kopi')} | {(chunk.get('metadata') or {}).get('page_label', '')}\n{chunk['content']}"
        for index, chunk in enumerate(context_chunks)
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Konteks dari basis pengetahuan:\n\n{context}\n\nPertanyaan: {question}"}
    ]

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.1,
        max_tokens=1200
    )

    return response.choices[0].message.content or ""


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: uv run python -m rag.generator <question>")
        sys.exit(1)

    question = sys.argv[1]
    from retrieval.retriever import get_relevant_chunks
    chunks = get_relevant_chunks(question)

    if not chunks:
        print("No relevant chunks found.")
        sys.exit(1)

    answer = generate_answer(question, chunks)
    print(f"Q: {question}")
    print(f"A: {answer}")
