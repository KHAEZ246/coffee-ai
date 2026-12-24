# coffe.ai

Asisten kopi berbasis RAG dengan bot Telegram dan antarmuka web lokal. Jawaban web menyertakan tautan sumber yang ditemukan pada pencarian.

## Fitur

- Chat web dengan judul otomatis berbasis topik, riwayat, pin, rename, dan hapus.
- Sitasi angka di dalam jawaban dengan pratinjau hover dan tautan sumber.
- Koreksi konservatif untuk typo domain kopi sebelum retrieval; teks asli tetap tersimpan.
- Pustaka admin untuk melihat sumber terindeks, topik, jumlah potongan, dan halaman.
- Unggah PDF, Markdown, atau TXT bersama metadata judul, penulis/lembaga, tahun, penerbit, dan URL.
- Ingestion PDF per halaman; pemotongan teks mengikuti paragraf, judul, dan batas kalimat bila memungkinkan.
- 52 ringkasan kopi berbahasa Indonesia bersumber dimasukkan ke koleksi embedding saat aplikasi web pertama kali dijalankan.
- Bot Telegram tetap tersedia melalui `main.py`.

## Menjalankan 

```powershell
uv sync
Copy-Item .env.example .env
```

Isi `GROQ_API_KEY` di `.env`, lalu jalankan UI:

```powershell
uv run python web_app.py
```

Buka `http://127.0.0.1:8000`. Server hanya mengikat ke komputer lokal secara default. UI admin prototipe ini belum memakai autentikasi, jadi jangan ubah `WEB_HOST` ke alamat publik sebelum menambahkan login dan pembatasan unggahan.

Untuk bot Telegram, isi `TELEGRAM_BOT_TOKEN` dan jalankan:

```powershell
uv run python main.py
```

## Embedding dan retrieval

Aplikasi memakai `intfloat/multilingual-e5-base` secara eksplisit untuk teks Indonesia. Dokumen dan pertanyaan diberi awalan `passage:` dan `query:`; koleksinya terpisah (`coffee_knowledge_e5_base`) sehingga embedding lama tidak tercampur. Pembanding MiniLM Chroma (`all-MiniLM-L6-v2`) tetap tersedia di koleksi `coffee_knowledge`.

Evaluasi terakhir dijalankan pada korpus 52 ringkasan dengan 40 pertanyaan berlabel (35 dapat dijawab dan 5 seharusnya ditolak). Hasilnya mengukur kecocokan ID sumber acuan pada lima hasil teratas; ini proksi terukur, bukan penilaian semantik penuh Ragas.

| Model | Hit@5 | MRR | Presisi ID@5 | F1 abstain |
|---|---:|---:|---:|---:|
| Chroma MiniLM | 0.971 | 0.867 | 0.503 | 0.943 |
| multilingual-e5-base | 1.000 | 0.877 | 0.537 | 1.000 |

E5 menjadi default karena unggul pada MRR, presisi ID@5, dan F1 abstain dalam benchmark ini. F1 ambang dihitung pada set benchmark yang sama sehingga berpotensi optimistis; gunakan set holdout terpisah untuk mengukur generalisasi. Ambang jarak per model tersimpan di `data/retrieval_eval_report.json`; retrieval menggabungkan peringkat dense dengan BM25 lokal, lalu menolak hasil yang melewati ambang. Ingestion memotong teks mengikuti paragraf/judul dan menyimpan metadata sumber, halaman, serta versi chunker. Ingestion ulang memakai upsert dan mengganti potongan lama setelah versi baru siap.

Jalankan ulang pembandingan setelah memperbarui sumber atau pertanyaan:

```powershell
uv run python evaluation\evaluate_retrieval.py
```

Kumpulan acuan ada di `evaluation/coffee_retrieval_benchmark.json`. Hit@5/Recall@5 mengukur apakah sumber acuan muncul pada lima hasil; MRR memberi nilai lebih tinggi pada sumber yang muncul di peringkat awal; Presisi ID@5 mengukur porsi potongan lima besar yang berasal dari sumber acuan; F1 abstain mengukur keputusan menjawab atau menolak untuk pertanyaan yang seharusnya dapat/tidak dapat dijawab. Ini evaluasi berbasis ID sumber, bukan metrik semantik penuh Ragas atau penilaian dukungan setiap klaim.

## Referensi bawaan

52 ringkasan tematik orisinal tersimpan di `data/knowledge/`, sedangkan metadata bibliografi ada di `data/sources.json` dan front matter tiap Markdown. Catatan itu ditulis ulang sebagai ringkasan dengan tautan sumber. Sumber yang lisensinya tidak jelas tidak disalin ke repo. Artikel open access pada daftar sumber menyebut lisensi CC BY 4.0; periksa halaman penerbit sebelum memakai ulang materi penuh.

Daftar ringkasan mencakup:

- FAO: metode natural, washed, semi-washed, panen, pengeringan.
- World Coffee Research: varietas/kultivar Arabika dan Robusta.
- International Trade Centre: mutu serta penyimpanan kopi hijau.
- FAO/WHO Codex: pemilahan, kebersihan, pengeringan, dan keamanan pascapanen.
- Genovese et al. (2025): metode seduh, air, ukuran giling, serta faktor rasa.
- Schmieder et al. (2023): laju alir, ukuran partikel, dan ekstraksi espresso.
- Smrke et al. (2022): studi penyimpanan biji sangrai setelah kemasan dibuka.

Dokumen yang diunggah dari UI disimpan di `data/uploads/` dan tidak masuk Git. Metadata tahun dan lisensi harus dilengkapi secara benar oleh pengunggah.

## Ingestion manual

```powershell
uv run python -m ingestion.ingest path/to/coffee.pdf
```

PDF dipecah per halaman; halaman sumber ditampilkan sebagai bagian dari sitasi. Markdown dapat menyimpan bibliografi pada front matter YAML sederhana. Contoh:

```yaml
---
title: "Panduan seduh"
author: "Nama penulis"
year: "2025"
publisher: "Penerbit"
url: "https://example.org/source"
topic: "Seduh"
---
Isi ringkasan atau dokumen.
```

## Struktur proyek

```text
web_app.py                 # API lokal untuk chat, pustaka, dan unggahan
web/                       # UI HTML/CSS/JavaScript dengan ikon SVG dan riwayat chat
data/knowledge/            # Ringkasan sumber yang ikut diindeks
data/sources.json          # Bibliografi dan catatan lisensi sumber
ingestion/ingest.py        # Ingestion PDF/Markdown dengan metadata halaman
retrieval/retriever.py     # Pencarian Chroma
rag/generator.py           # Jawaban Groq dengan penanda sumber
bot/handlers.py            # Handler Telegram
```
