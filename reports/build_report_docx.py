"""Build the expanded five-chapter Indonesian project report for coffe.ai."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
OUT = REPORTS / "coffe_ai_laporan_apa7.docx"
ASSETS = REPORTS / "report_assets"
ASSETS.mkdir(exist_ok=True)

INK = "252820"
PAPER = "F7F7F4"
ACCENT = "BC7849"
GREEN = "6D8C72"
MUTED = "77796F"
PALE = "E5BD8D"
FONT_PATH = "C:/Windows/Fonts/arial.ttf"
FONT_BOLD_PATH = "C:/Windows/Fonts/arialbd.ttf"


def img_font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD_PATH if bold else FONT_PATH, size)


def pc(color):
    return color if color.startswith("#") else "#" + color


def draw_flowchart(path: Path):
    width, height = 1500, 590
    im = Image.new("RGB", (width, height), pc(PAPER))
    draw = ImageDraw.Draw(im)
    steps = [
        ("01", "INPUT", "Pertanyaan +\nkoreksi typo", ACCENT),
        ("02", "RETRIEVAL", "Embedding E5\n+ pencarian BM25", GREEN),
        ("03", "GATE", "Ambang relevansi\n+ pilih bukti", GREEN),
        ("04", "GENERASI", "Groq menyusun\njawaban dari konteks", ACCENT),
        ("05", "SITASI", "Validasi ID sumber\n+ tampilkan tautan", GREEN),
    ]
    x0, y0, box_w, box_h, gap = 36, 148, 260, 224, 33
    for i, (number, title, desc, color) in enumerate(steps):
        x = x0 + i * (box_w + gap)
        draw.rounded_rectangle((x, y0, x + box_w, y0 + box_h), radius=22,
                               fill="#FFFFFF", outline="#E0E1D9", width=3)
        draw.rounded_rectangle((x, y0, x + 13, y0 + box_h), radius=7, fill=pc(color))
        draw.ellipse((x + 25, y0 + 25, x + 74, y0 + 74), fill=pc(color))
        draw.text((x + 37, y0 + 39), number, font=img_font(17, True), fill="#FFFFFF")
        draw.text((x + 25, y0 + 92), title, font=img_font(21, True), fill=pc(INK))
        for j, line in enumerate(desc.split("\n")):
            draw.text((x + 25, y0 + 133 + j * 31), line, font=img_font(17), fill=pc(MUTED))
        if i < len(steps) - 1:
            ax = x + box_w + 4
            ay = y0 + box_h // 2
            draw.line((ax, ay, ax + gap - 10, ay), fill=pc(ACCENT), width=5)
            draw.polygon([(ax + gap - 10, ay), (ax + gap - 23, ay - 10),
                          (ax + gap - 23, ay + 10)], fill=pc(ACCENT))
    draw.rounded_rectangle((195, 438, 1304, 528), radius=18, fill=pc(INK))
    note = "Jika sumber tidak cukup atau sitasi tidak valid, aplikasi memilih abstain."
    draw.text((244, 468), note, font=img_font(22, True), fill=pc(PAPER))
    im.save(path)


def draw_metric_chart(path: Path, providers: dict, question_count: int, note_count: int):
    width, height = 1400, 600
    im = Image.new("RGB", (width, height), pc(PAPER))
    d = ImageDraw.Draw(im)
    d.text((52, 32), "Benchmark retrieval  /  40 pertanyaan", font=img_font(30, True), fill=pc(INK))
    d.rounded_rectangle((930, 41, 961, 62), radius=7, fill=pc(ACCENT))
    d.text((976, 37), "MiniLM Chroma", font=img_font(17), fill=pc(INK))
    d.rounded_rectangle((1140, 41, 1171, 62), radius=7, fill=pc(GREEN))
    d.text((1186, 37), "multilingual-E5", font=img_font(17), fill=pc(INK))
    metrics = [
        ("Hit@5", providers["chroma"]["hit_rate_at_5"], providers["e5"]["hit_rate_at_5"]),
        ("MRR", providers["chroma"]["mean_reciprocal_rank"], providers["e5"]["mean_reciprocal_rank"]),
        ("Presisi ID@5", providers["chroma"]["mean_id_precision_at_5"], providers["e5"]["mean_id_precision_at_5"]),
        ("F1 abstain", providers["chroma"]["threshold_f1_on_benchmark"], providers["e5"]["threshold_f1_on_benchmark"]),
    ]
    x_label, x_bar, bar_w = 58, 275, 1010
    for i, (label, mini, e5) in enumerate(metrics):
        y = 120 + i * 115
        d.text((x_label, y + 5), label, font=img_font(20, True), fill=pc(INK))
        for offset, value, color in [(0, mini, pc(ACCENT)), (39, e5, pc(GREEN))]:
            yb = y + offset
            d.rounded_rectangle((x_bar, yb, x_bar + bar_w, yb + 25), radius=9, fill="#E4E5DE")
            d.rounded_rectangle((x_bar, yb, x_bar + int(bar_w * value), yb + 25), radius=9, fill=color)
            d.text((x_bar + int(bar_w * value) + 12, yb + 1), f"{value:.3f}".replace(".", ","), font=img_font(16, True), fill=pc(INK))
    d.text((60, 550), f"Benchmark terbaru: {question_count} pertanyaan, {note_count} ringkasan.",
           font=img_font(16), fill=pc(MUTED))
    im.save(path)


def shade(cell, color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tcpr.append(shd)


def set_cell(cell, text, *, bold=False, color=INK, size=8.7, align=None):
    cell.text = ""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    r.bold = bold
    r.font.name = "Aptos"
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor.from_string(color)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_hyperlink(paragraph, text, url, size=9):
    part = paragraph.part
    rid = part.relate_to(url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rid)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), GREEN)
    rpr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(underline)
    font_size = OxmlElement("w:sz")
    font_size.set(qn("w:val"), str(int(size * 2)))
    rpr.append(font_size)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("coffe.ai  ·  ")
    run.font.name = "Aptos"
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string(MUTED)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    paragraph._p.append(fld)


def setup_doc():
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.67)
    sec.bottom_margin = Inches(0.62)
    sec.left_margin = Inches(0.78)
    sec.right_margin = Inches(0.78)
    sec.header_distance = Inches(0.28)
    sec.footer_distance = Inches(0.28)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(9.6)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(4.5)
    normal.paragraph_format.line_spacing = 1.06
    for name, size, color in [("Title", 32, INK), ("Heading 1", 18, INK),
                              ("Heading 2", 12.3, ACCENT), ("Heading 3", 10, GREEN)]:
        style = doc.styles[name]
        style.font.name = "Georgia" if name == "Title" else "Aptos Display"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(7 if name != "Heading 1" else 0)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.keep_with_next = True
    header = sec.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = header.add_run("coffe.ai   /   LAPORAN PROYEK NLP")
    r.font.name = "Aptos"
    r.font.size = Pt(8)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(GREEN)
    add_page_number(sec.footer.paragraphs[0])
    add_page_number(sec.first_page_footer.paragraphs[0])
    return doc


def body(doc, text, *, italic=False, bold_prefix=None):
    p = doc.add_paragraph()
    if bold_prefix and text.startswith(bold_prefix):
        r = p.add_run(bold_prefix)
        r.bold = True
        p.add_run(text[len(bold_prefix):])
    else:
        r = p.add_run(text)
        r.italic = italic
    return p


def bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Inches(0.23)
    p.paragraph_format.first_line_indent = Inches(-0.13)
    p.paragraph_format.space_after = Pt(3)
    p.add_run(text)
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(7)
    r = p.add_run(text)
    r.italic = True
    r.font.name = "Aptos"
    r.font.size = Pt(8.5)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    return p


def heading(doc, text, level=1):
    return doc.add_heading(text, level=level)


def add_table(doc, headers, rows, widths=None, size=8.3):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    if widths:
        for col, width in zip(table.columns, widths):
            col.width = Inches(width)
    for cell, title in zip(table.rows[0].cells, headers):
        shade(cell, INK)
        set_cell(cell, title, bold=True, color="FFFFFF", size=size)
    set_repeat_table_header(table.rows[0])
    for ridx, values in enumerate(rows):
        cells = table.add_row().cells
        if widths:
            for cell, width in zip(cells, widths):
                cell.width = Inches(width)
        for cell, value in zip(cells, values):
            shade(cell, "FFFFFF" if ridx % 2 == 0 else "EFEFE9")
            set_cell(cell, str(value), size=size)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def page_break(doc):
    doc.add_page_break()


def add_reference(doc, authors, year, title, url=None, *, title_italic=True,
                  descriptor=None, venue=None, volume=None, issue=None,
                  article=None, publisher=None):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.5)
    p.paragraph_format.first_line_indent = Inches(-0.5)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 2.0
    r = p.add_run(f"{authors} ({year}). ")
    r.font.size = Pt(9)
    r.font.name = "Aptos"
    r = p.add_run(title)
    r.italic = title_italic
    r.font.size = Pt(9)
    if descriptor:
        r = p.add_run(f" {descriptor}")
        r.font.size = Pt(9)
    if venue:
        p.add_run(". ")
        r = p.add_run(venue)
        r.italic = True
        r.font.size = Pt(9)
        if volume:
            r = p.add_run(f", {volume}")
            r.italic = True
            r.font.size = Pt(9)
        if issue:
            r = p.add_run(f"({issue})")
            r.font.size = Pt(9)
        if article:
            r = p.add_run(f", {article}")
            r.font.size = Pt(9)
    if publisher:
        p.add_run(". ")
        r = p.add_run(publisher.rstrip(". "))
        r.font.size = Pt(9)
    p.add_run(". ")
    if url:
        add_hyperlink(p, url, url, size=9)
    return p


def make_report():
    flow = ASSETS / "alur_rag.png"
    chart = ASSETS / "benchmark_retrieval.png"
    eval_path = ROOT / "data" / "retrieval_eval_report.json"
    eval_data = json.loads(eval_path.read_text(encoding="utf-8"))
    providers = eval_data["providers"]
    question_count = eval_data["question_count"]
    note_count = len(list((ROOT / "data" / "knowledge").glob("*.md")))
    answerable_count = providers["e5"]["answerable_questions"]
    unanswerable_count = providers["e5"]["unanswerable_questions"]
    fmt = lambda value: f"{value:.4f}".replace(".", ",")
    draw_flowchart(flow)
    draw_metric_chart(chart, providers, question_count, note_count)
    ui_shot = REPORTS / "demo_assets" / "chat-rag.png"

    doc = setup_doc()
    doc.core_properties.title = "Laporan Proyek coffe.ai: Asisten Kopi Berbasis RAG"
    doc.core_properties.subject = "Laporan lima bab pengembangan aplikasi RAG kopi"
    doc.core_properties.author = "Tim Proyek coffe.ai"
    doc.core_properties.keywords = "RAG, kopi, multilingual E5, ChromaDB, retrieval"

    # Page 1: cover
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(55)
    r = p.add_run("LAPORAN PROYEK  /  NATURAL LANGUAGE PROCESSING")
    r.font.size = Pt(10)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(ACCENT)
    title = doc.add_paragraph(style="Title")
    title.paragraph_format.space_before = Pt(36)
    title.paragraph_format.space_after = Pt(10)
    title.add_run("coffe.ai")
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(16)
    r = p.add_run("Pengembangan Asisten Kopi Berbasis Retrieval-Augmented Generation")
    r.font.name = "Aptos Display"
    r.font.size = Pt(19)
    r.font.color.rgb = RGBColor.from_string(GREEN)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(27)
    r = p.add_run("Laporan lima bab: latar belakang, tinjauan pustaka, metodologi, hasil, dan kesimpulan")
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor.from_string(MUTED)
    # Simple identity panel. Unknown author/course identities remain fill-in fields.
    t = doc.add_table(rows=4, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    for row, (label, value) in zip(t.rows, [
        ("Nama", "[Isi nama mahasiswa]"),
        ("NIM", "[Isi NIM]"),
        ("Mata kuliah", "Natural Language Processing"),
        ("Institusi / program studi", "[Isi institusi dan program studi]"),
    ]):
        row.cells[0].width = Inches(2.1)
        row.cells[1].width = Inches(4.2)
        shade(row.cells[0], INK)
        shade(row.cells[1], "EFEFE9")
        set_cell(row.cells[0], label, bold=True, color="FFFFFF", size=9)
        set_cell(row.cells[1], value, color=INK, size=9)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(42)
    r = p.add_run("20 Desember 2026  ·  Versi laporan berdasarkan kondisi proyek yang diperiksa pada tanggal tersebut")
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor.from_string(MUTED)

    # Page 2: abstract and contents
    page_break(doc)
    heading(doc, "Ringkasan", 1)
    body(doc, "coffe.ai adalah prototipe asisten kopi berbasis retrieval-augmented generation (RAG). Sistem mengambil potongan pengetahuan dari koleksi ChromaDB sebelum model bahasa menyusun jawaban. Aplikasi menyediakan antarmuka web lokal, riwayat percakapan, pustaka, unggah dokumen, dan sitasi bernomor yang terhubung ke metadata sumber. Embedding multilingual-E5-base digunakan sebagai konfigurasi utama; pencarian menggabungkan pencarian dense dengan BM25 dan gerbang jarak relevansi. (Lewis et al., 2020; Wang et al., 2024).")
    body(doc, "Saat pemeriksaan, pustaka web menampilkan 52 dokumen dan 89 potongan terindeks. Folder knowledge berisi 52 ringkasan Markdown; data bibliografi tersimpan dalam 35 rekaman di sources.json. Berkas sumber asli tidak seluruhnya disimpan lokal: hanya satu PDF ditemukan di data, sedangkan banyak rujukan lain berupa metadata dan tautan. Karena itu, jawaban saat ini terutama bersandar pada ringkasan lokal, bukan salinan penuh seluruh publikasi.")
    body(doc, f"Benchmark internal terbaru membandingkan MiniLM Chroma dan multilingual-E5 pada {question_count} pertanyaan ({answerable_count} dapat dijawab, {unanswerable_count} seharusnya ditolak) setelah seluruh {note_count} ringkasan Markdown diindeks. E5 mencatat Hit@5 {fmt(providers['e5']['hit_rate_at_5'])}; MRR {fmt(providers['e5']['mean_reciprocal_rank'])}; presisi ID@5 {fmt(providers['e5']['mean_id_precision_at_5'])}; dan F1 abstain {fmt(providers['e5']['threshold_f1_on_benchmark'])}. Threshold dipilih dari benchmark yang sama, sehingga F1 perlu dikonfirmasi pada data uji terpisah. (Coffee AI Assistant, 2026).")
    heading(doc, "Isi laporan", 2)
    add_table(doc, ["Bagian", "Isi", "Halaman"], [
        ("Bab I", "Pendahuluan: latar belakang, rumusan masalah, tujuan, batasan", "3"),
        ("Bab II", "Tinjauan pustaka dan konsep teknis", "4"),
        ("Bab III", "Metodologi, alur sistem, korpus, dan implementasi", "5–6"),
        ("Bab IV", "Hasil benchmark dan pembahasan", "7–8"),
        ("Bab V", "Kesimpulan dan saran", "9"),
        ("Daftar pustaka", "Sumber ilmiah, dokumentasi, dan artefak proyek", "10"),
    ], widths=[1.25, 4.55, 0.6], size=8.5)

    # Page 3: Chapter I
    page_break(doc)
    heading(doc, "BAB I  PENDAHULUAN", 1)
    heading(doc, "1.1 Latar Belakang", 2)
    body(doc, "Informasi tentang kopi tersebar dalam panduan budidaya, dokumen pascapanen, artikel riset ekstraksi, dan referensi praktik seduh. Pengguna sering membutuhkan jawaban praktis yang tetap dapat ditelusuri ke sumbernya. Model bahasa generatif dapat menyusun penjelasan yang lancar, tetapi pengetahuan di dalam model tidak otomatis menunjukkan dokumen mana yang mendukung suatu klaim. RAG menggabungkan pencarian dokumen eksternal dengan generasi bahasa agar konteks yang ditemukan dapat diberikan kepada model saat menjawab (Lewis et al., 2020).")
    body(doc, "Proyek coffe.ai mengembangkan asisten kopi berbahasa Indonesia dengan korpus lokal dan sitasi yang dapat dibuka. Referensi domainnya mencakup katalog varietas World Coffee Research, manual pengolahan kopi FAO, serta penelitian tentang ekstraksi espresso dan penyimpanan biji sangrai (World Coffee Research, n.d.; Winston et al., 2005; Schmieder et al., 2023; Smrke et al., 2022).")
    heading(doc, "1.2 Rumusan Masalah", 2)
    bullet(doc, "Bagaimana membangun alur tanya-jawab kopi yang mengambil konteks relevan sebelum membuat jawaban?")
    bullet(doc, "Bagaimana menampilkan sumber agar pengguna dapat memeriksa asal jawaban?")
    bullet(doc, "Bagaimana membandingkan embedding dan mengurangi jawaban saat bukti yang ditemukan lemah?")
    heading(doc, "1.3 Tujuan", 2)
    bullet(doc, "Membangun prototipe web lokal untuk percakapan pengetahuan kopi.")
    bullet(doc, "Mengindeks ringkasan dan dokumen dengan metadata bibliografi serta halaman bila tersedia.")
    bullet(doc, "Menerapkan sitasi yang diambil dari hasil retrieval dan mengevaluasi retrieval pada pertanyaan berlabel.")
    heading(doc, "1.4 Batasan dan Manfaat", 2)
    body(doc, "Ruang lingkupnya adalah domain kopi, antarmuka lokal, dan dua pembanding embedding. Korpus memuat ringkasan Markdown; hanya sebagian sumber yang disimpan sebagai PDF asli. Benchmark kecil mengukur retrieval berbasis ID, bukan kualitas semantik seluruh klaim. Manfaat prototipe ini adalah menyediakan cara eksplorasi topik kopi yang menunjukkan rujukan, sekaligus menjadi dasar untuk eksperimen NLP lanjutan.")

    # Page 4: Chapter II
    page_break(doc)
    heading(doc, "BAB II  TINJAUAN PUSTAKA", 1)
    heading(doc, "2.1 Retrieval-Augmented Generation", 2)
    body(doc, "RAG menghubungkan model generatif dengan memori non-parametrik berupa koleksi dokumen. Pada tahap pencarian, sistem mengambil passage yang dianggap relevan; passage tersebut menjadi konteks untuk penyusunan jawaban. Tujuannya adalah memberi model bukti eksternal dan mendukung pembaruan pengetahuan tanpa melatih ulang model untuk setiap dokumen (Lewis et al., 2020). RAG tetap dapat gagal bila chunk yang diambil tidak relevan, konteks tidak cukup, atau model salah menggunakan konteks.")
    heading(doc, "2.2 Embedding Multibahasa dan Pencarian Hibrida", 2)
    body(doc, "Embedding memetakan teks ke vektor agar pertanyaan dan passage yang bermakna serupa dapat ditemukan walaupun kata-katanya tidak identik. Multilingual-E5 tersedia dalam ukuran small, base, dan large; laporan teknisnya menjelaskan pelatihan pada data multibahasa. Kartu model mensyaratkan awalan `query:` untuk pertanyaan dan `passage:` untuk dokumen pada tugas retrieval asimetris (Wang et al., 2024; intfloat, n.d.).")
    body(doc, "Sistem juga menghitung BM25 lokal untuk kecocokan kata dan menggabungkan peringkat dense dan leksikal menggunakan reciprocal-rank fusion sederhana (Cormack et al., 2009). Pendekatan hibrida membantu ketika pertanyaan mengandung istilah teknis atau nama yang muncul persis di dokumen. Chroma menyimpan teks, embedding, dan metadata; jika fungsi embedding tidak dipilih, dokumentasi Chroma menyebut default all-MiniLM-L6-v2 (Chroma, n.d.).")
    heading(doc, "2.3 Pengetahuan Kopi dan Keterlacakan", 2)
    body(doc, "Manual FAO menggambarkan tahapan panen dan pengolahan, termasuk proses natural dan washed (Winston et al., 2005). Katalog World Coffee Research merangkum karakteristik varietas Arabika dan Robusta. Studi Schmieder et al. (2023) meneliti hubungan laju alir, ukuran partikel, suhu, dan kinetika ekstraksi espresso. Studi Smrke et al. (2022) membandingkan cara menyimpan biji sangrai utuh setelah kemasan dibuka. Sumber-sumber ini dipakai sebagai dasar ringkasan, bukan sebagai pengganti evaluasi ahli kopi.")
    heading(doc, "2.4 Evaluasi Retrieval", 2)
    body(doc, "Hit@5 menunjukkan apakah sumber acuan muncul di lima hasil teratas. MRR memberi bobot lebih tinggi jika sumber pertama yang relevan berada di posisi awal. Presisi ID@5 mengukur bagian hasil yang ID sumbernya cocok dengan acuan. Ragas membedakan pemeriksaan berbasis ID dari Context Precision yang menggunakan penilaian terhadap relevansi konteks; keduanya tidak boleh disamakan sebagai pengukuran dukungan semantik per klaim (Ragas, n.d.). F1 abstain di proyek ini mengevaluasi pemisahan contoh yang dapat dijawab dan yang seharusnya ditolak.")

    # Page 5: Chapter III flow diagram
    page_break(doc)
    heading(doc, "BAB III  METODOLOGI", 1)
    heading(doc, "3.1 Tahapan Pengembangan", 2)
    body(doc, "Pengembangan dilakukan secara bertahap: (1) memeriksa struktur awal bot dan penyimpanan; (2) menyusun ringkasan tematik berbahasa Indonesia dan metadata sumber; (3) mengindeks dokumen dengan dua konfigurasi embedding; (4) membangun antarmuka percakapan dan pustaka; (5) menguji retrieval menggunakan pertanyaan berlabel dan contoh chat langsung. Ini adalah prototipe rekayasa perangkat lunak, bukan studi eksperimental terkontrol pada pengguna.")
    heading(doc, "3.2 Alur Pemrosesan RAG", 2)
    body(doc, "Pertanyaan pengguna masuk ke lapisan web, kemudian normalisasi typo domain kopi dijalankan secara konservatif. Retriever mencari kandidat pada koleksi Chroma menggunakan E5 dan melakukan pencarian kata kunci BM25 pada dokumen yang sama. Peringkat digabung, lalu gerbang relevansi membandingkan jarak dense terbaik dengan ambang per provider. Jika konteks tersedia, model Groq menerima pertanyaan dan potongan terpilih beserta label sitasi. Backend memeriksa bahwa nomor sitasi yang muncul merujuk ke hasil retrieval; UI menautkan nomor tersebut ke kartu sumber.")
    doc.add_picture(str(flow), width=Inches(6.75))
    caption(doc, "Gambar 1. Alur pemrosesan RAG pada coffe.ai. Sumber: dokumentasi dan kode proyek (Coffee AI Assistant, 2026).")
    body(doc, "Apabila gerbang relevansi menolak semua hasil, aplikasi mengembalikan pesan bahwa sumber belum cukup. Jika model mengeluarkan penanda sitasi kosong atau tidak valid, backend juga dapat mengganti jawaban dengan respons abstain. Validasi nomor ini menjaga sitasi agar berasal dari hasil pencarian, tetapi belum membuktikan bahwa setiap kalimat didukung secara semantik.")

    # Page 6: Chapter III implementation and UI figure
    page_break(doc)
    heading(doc, "BAB III  METODOLOGI (LANJUTAN)", 1)
    heading(doc, "3.3 Korpus dan Ingestion", 2)
    body(doc, "Pada saat pemeriksaan, direktori data/knowledge memuat 52 file Markdown berupa ringkasan sumber. Metadata bibliografi terpisah tersedia di data/sources.json dengan 35 rekaman. Folder data juga berisi satu PDF, modulbarista.pdf. Artinya, semua publikasi yang ditautkan belum diunduh sebagai file lokal. Ringkasan yang bersumber disimpan di lokal dan tautannya menjadi metadata rujukan; hak penggunaan materi penuh tetap mengikuti penerbit.")
    body(doc, "Ingestion PDF mengekstrak teks per halaman sehingga chunk dapat membawa nomor halaman. Markdown dan TXT diproses sebagai konten tanpa nomor halaman fisik, dengan label bagian/rujukan. Pemotongan mempertahankan judul dan paragraf sejauh memungkinkan, lalu membagi paragraf panjang pada batas kalimat. Identitas chunk memuat hash konten, sumber, halaman, dan indeks; proses upsert menulis versi baru dan menghapus ID lama yang tidak lagi dipakai (Coffee AI Assistant, 2026).")
    add_table(doc, ["Komponen", "Implementasi yang diperiksa"], [
        ("Antarmuka", "HTML, CSS, JavaScript; chat dan pustaka web lokal"),
        ("API dan model", "FastAPI; Groq dengan model terkonfigurasi openai/gpt-oss-120b"),
        ("Penyimpanan", "ChromaDB untuk vektor; SQLite untuk percakapan"),
        ("Dokumen", "PDF, Markdown, TXT; metadata judul, penulis, tahun, URL, halaman/bagian"),
    ], widths=[1.45, 5.4], size=8.3)
    if ui_shot.exists():
        doc.add_picture(str(ui_shot), width=Inches(5.8))
        caption(doc, "Gambar 2. Antarmuka chat dengan sitasi inline dan kartu rujukan. Sumber: tangkapan layar aplikasi coffe.ai.")
    body(doc, "Komponen UI mendukung chat baru, riwayat dengan judul otomatis, pin, rename dan hapus, serta pustaka dengan pencarian dan pagination sepuluh dokumen per halaman. UI admin masih dimaksudkan untuk localhost dan belum dilengkapi autentikasi.")

    # Page 7: Chapter IV quantitative results
    page_break(doc)
    heading(doc, "BAB IV  HASIL DAN PEMBAHASAN", 1)
    heading(doc, "4.1 Hasil Evaluasi Retrieval", 2)
    body(doc, f"Laporan evaluasi menyimpan {question_count} pertanyaan berlabel: {answerable_count} mempunyai sumber acuan dan {unanswerable_count} tidak mempunyai sumber acuan. Dua provider dibandingkan pada koleksi terpisah dengan semua {note_count} ringkasan yang tersedia. Hit@5, MRR, dan presisi ID@5 dihitung pada pertanyaan yang dapat dijawab; ambang abstain dipilih dengan memaksimalkan F1 pada benchmark tersebut.")
    add_table(doc, ["Model", "Hit@5", "MRR", "Presisi ID@5", "F1 abstain"], [
        ("MiniLM Chroma", fmt(providers["chroma"]["hit_rate_at_5"]), fmt(providers["chroma"]["mean_reciprocal_rank"]), fmt(providers["chroma"]["mean_id_precision_at_5"]), fmt(providers["chroma"]["threshold_f1_on_benchmark"])),
        ("multilingual-E5-base", fmt(providers["e5"]["hit_rate_at_5"]), fmt(providers["e5"]["mean_reciprocal_rank"]), fmt(providers["e5"]["mean_id_precision_at_5"]), fmt(providers["e5"]["threshold_f1_on_benchmark"])),
    ], widths=[1.55, 1.0, 0.9, 1.35, 1.25], size=8.2)
    doc.add_picture(str(chart), width=Inches(6.8))
    caption(doc, f"Gambar 3. Perbandingan metrik retrieval pada benchmark {question_count} pertanyaan dan {note_count} ringkasan saat ini.")
    hit_delta = providers["e5"]["hit_rate_at_5"] - providers["chroma"]["hit_rate_at_5"]
    mrr_delta = providers["e5"]["mean_reciprocal_rank"] - providers["chroma"]["mean_reciprocal_rank"]
    precision_delta = providers["e5"]["mean_id_precision_at_5"] - providers["chroma"]["mean_id_precision_at_5"]
    hit_delta_text = f"{hit_delta*100:.2f}".replace(".", ",")
    body(doc, f"Pada set ini E5 unggul pada keempat metrik. Selisih E5 terhadap MiniLM adalah {hit_delta_text} poin persentase pada Hit@5, {fmt(mrr_delta)} pada MRR, {fmt(precision_delta)} pada presisi ID@5, dan {fmt(providers['e5']['threshold_f1_on_benchmark']-providers['chroma']['threshold_f1_on_benchmark'])} pada F1 abstain. F1 dihitung setelah threshold dipilih pada benchmark yang sama; hasil sempurna untuk E5 pada sampel ini bukan estimasi independen dan perlu divalidasi pada set holdout.")

    # Page 8: Chapter IV functional results and limitations
    page_break(doc)
    heading(doc, "BAB IV  HASIL DAN PEMBAHASAN (LANJUTAN)", 1)
    heading(doc, "4.2 Uji Alur Percakapan", 2)
    body(doc, "Sesi demo langsung memperlihatkan satu percakapan berisi tiga pertanyaan kopi dan satu pertanyaan di luar domain. Tiga pertanyaan tentang natural versus washed, aliran espresso, dan penyimpanan biji sangrai dijawab dengan sitasi dan kartu sumber. Pertanyaan tentang perbaikan ban mobil ditolak karena sistem hanya ditujukan untuk pengetahuan kopi. Hasil tersebut menunjukkan alur dasar UI, retrieval, generasi, sitasi, dan abstain dapat bekerja untuk contoh yang dipilih; hasil ini bukan uji penerimaan pengguna.")
    add_table(doc, ["Aspek", "Hasil yang diamati", "Catatan"], [
        ("Korpus saat ini", "52 catatan Markdown; 89 chunk terindeks", "Diperiksa dari API lokal"),
        ("Bibliografi", "35 rekaman metadata sumber", "Tidak berarti 35 file sumber lokal"),
        ("File sumber lokal", "1 PDF: modulbarista.pdf", "Sumber lain umumnya tautan + ringkasan"),
        ("Pertanyaan demo", "3 jawaban bersitasi; 1 out-of-domain ditolak", "Uji kualitatif terbatas"),
    ], widths=[1.4, 2.65, 2.7], size=8.0)
    heading(doc, "4.3 Batasan dan Interpretasi", 2)
    bullet(doc, f"Benchmark sudah mencakup semua {note_count} ringkasan saat ini, tetapi hanya berisi {question_count} pertanyaan dan threshold dipilih pada set yang sama. Gunakan set holdout untuk mengukur generalisasi.")
    bullet(doc, "Presisi ID@5 hanya membandingkan ID sumber terhadap label acuan. Metrik ini tidak menilai apakah isi jawaban setia pada konteks atau tiap klaim didukung.")
    bullet(doc, "F1 threshold dikalibrasi pada sampel kecil yang sama; hasil perlu dikonfirmasi dengan data uji terpisah dan pertanyaan beragam.")
    bullet(doc, "Sitasi divalidasi dari nomor yang tersedia pada retrieval, tetapi model masih dapat salah menyematkan nomor pada klaim. Pemeriksaan manusia tetap diperlukan.")
    bullet(doc, "Uji awal pertanyaan tentang mineral air kopi menghasilkan abstain sitasi. Ini menunjukkan sistem dapat terlalu konservatif untuk sebagian pertanyaan kopi, bukan hanya pertanyaan luar domain.")
    body(doc, "Dengan demikian, skor retrieval yang tinggi adalah bukti awal bahwa pencarian menemukan sumber acuan, bukan bukti bahwa keseluruhan jawaban telah tervalidasi. Evaluasi generasi dan keterlacakan klaim menjadi pekerjaan lanjutan.")

    # Page 9: Chapter V
    page_break(doc)
    heading(doc, "BAB V  KESIMPULAN DAN SARAN", 1)
    heading(doc, "5.1 Kesimpulan", 2)
    body(doc, "Proyek coffe.ai menghasilkan prototipe web RAG berbahasa Indonesia untuk pengetahuan kopi. Sistem menggabungkan koleksi ChromaDB, embedding multilingual-E5-base, pencarian kata kunci BM25, ambang relevansi, model generatif Groq, validasi ID sitasi, dan UI web lokal. Ingestion mendukung PDF per halaman serta catatan Markdown/TXT; percakapan disimpan secara lokal. Pustaka saat ini menampilkan 52 catatan dan API melaporkan 89 potongan teks.")
    body(doc, f"Pada benchmark {question_count} pertanyaan yang kini dijalankan terhadap {note_count} ringkasan, E5 memperoleh hasil lebih baik daripada MiniLM untuk Hit@5, MRR, presisi ID@5, dan F1 abstain. Metrik yang digunakan belum mengevaluasi dukungan semantik setiap klaim, dan F1 threshold berasal dari set yang juga dipakai untuk kalibrasi. Demo percakapan menunjukkan tiga respons kopi dengan sitasi serta penolakan pertanyaan di luar topik. Basis pengetahuan lokal didominasi ringkasan Markdown, sedangkan sumber asli tidak seluruhnya diunduh.")
    heading(doc, "5.2 Saran Pengembangan", 2)
    bullet(doc, "Pertahankan evaluasi pada korpus terkini, lalu pisahkan data kalibrasi threshold dan data uji akhir agar estimasi tidak optimistis.")
    bullet(doc, "Tambah evaluasi generasi: faithfulness, relevansi konteks, dan audit manual dukungan klaim. Laporkan metrik ID dan semantik secara terpisah.")
    bullet(doc, "Unduh dan simpan dokumen sumber yang memang berlisensi atau diizinkan untuk penggunaan lokal; catat URL, penerbit, tanggal akses, lisensi, dan halaman. Pertahankan ringkasan untuk sumber yang tidak boleh disalin.")
    bullet(doc, "Tingkatkan ekstraksi PDF, OCR untuk dokumen hasil pindai, penanganan pertanyaan kopi yang terlalu konservatif, serta uji variasi bahasa dan typo.")
    bullet(doc, "Tambahkan autentikasi dan batas unggahan sebelum admin web dipakai di jaringan selain localhost.")
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    r = p.add_run("Rekomendasi prioritas: evaluasi ulang pada korpus terkini dan audit keterdukungan klaim sebelum memperbesar koleksi sumber.")
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(ACCENT)

    # Page 10: References
    page_break(doc)
    heading(doc, "DAFTAR PUSTAKA", 1)
    body(doc, "Daftar pustaka mengikuti APA edisi ke-7: urut alfabetis, tanpa nomor urut, menggunakan inden gantung, dan menuliskan DOI sebagai tautan.")
    refs = [
        {"authors":"Chroma", "year":"n.d.", "title":"Embedding functions", "url":"https://docs.trychroma.com/docs/embeddings/embedding-functions"},
        {"authors":"Coffee AI Assistant", "year":"2026", "title":"Kode sumber, korpus ringkasan, benchmark retrieval, dan laporan evaluasi proyek coffe.ai", "descriptor":"[Perangkat lunak dan artefak proyek]", "publisher":"Repositori lokal proyek."},
        {"authors":"Cormack, G. V., Clarke, C. L. A., & Büttcher, S.", "year":"2009", "title":"Reciprocal rank fusion outperforms Condorcet and individual rank learning methods", "title_italic":False, "venue":"Proceedings of the 32nd Annual International ACM SIGIR Conference on Research and Development in Information Retrieval", "article":"pp. 758–759", "publisher":"Association for Computing Machinery", "url":"https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf"},
        {"authors":"intfloat", "year":"n.d.", "title":"multilingual-e5-base", "descriptor":"[Model sentence-transformers]", "publisher":"Hugging Face.", "url":"https://huggingface.co/intfloat/multilingual-e5-base"},
        {"authors":"Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W.-T., Rocktäschel, T., Riedel, S., & Kiela, D.", "year":"2020", "title":"Retrieval-augmented generation for knowledge-intensive NLP tasks", "title_italic":False, "venue":"Advances in Neural Information Processing Systems", "volume":"33", "article":"pp. 9459–9474", "publisher":"Curran Associates, Inc.", "url":"https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html"},
        {"authors":"Ragas", "year":"n.d.", "title":"Context precision", "url":"https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/"},
        {"authors":"Schmieder, B. K. L., Pannusch, V. B., Vannieuwenhuyse, L., Briesen, H., & Minceva, M.", "year":"2023", "title":"Influence of flow rate, particle size, and temperature on espresso extraction kinetics", "title_italic":False, "venue":"Foods", "volume":"12", "issue":"15", "article":"Article 2871", "url":"https://doi.org/10.3390/foods12152871"},
        {"authors":"Smrke, S., Adam, J., Mühlemann, S., Lantz, I., & Yeretzian, C.", "year":"2022", "title":"Effects of different coffee storage methods on coffee freshness after opening of packages", "title_italic":False, "venue":"Food Packaging and Shelf Life", "volume":"33", "article":"Article 100893", "url":"https://doi.org/10.1016/j.fpsl.2022.100893"},
        {"authors":"Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R., & Wei, F.", "year":"2024", "title":"Multilingual E5 text embeddings: A technical report", "descriptor":"[Preprint]", "publisher":"arXiv.", "url":"https://arxiv.org/abs/2402.05672"},
        {"authors":"Winston, E., Op de Laak, J., Marsh, T., Lempke, H., & Chapman, K.", "year":"2005", "title":"Arabica coffee manual for Lao PDR", "publisher":"Food and Agriculture Organization of the United Nations, Regional Office for Asia and the Pacific.", "url":"https://laocoffee.org/wp-content/uploads/2018/06/arabica-coffee-manual-for-lao-pdr-fao-2005.pdf"},
        {"authors":"World Coffee Research", "year":"n.d.", "title":"Coffee varieties catalog", "url":"https://varieties.worldcoffeeresearch.org/"},
    ]
    for ref in refs:
        add_reference(doc, **ref)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    r = p.add_run("Catatan akses korpus: tautan publik dalam daftar ini merupakan rujukan bibliografis. Kecuali modulbarista.pdf, dokumen sumber tidak seluruhnya disimpan di data lokal; koleksi utama terdiri dari ringkasan beratribusi di data/knowledge/.")
    r.italic = True
    r.font.size = Pt(8.3)
    r.font.color.rgb = RGBColor.from_string(MUTED)

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    make_report()
