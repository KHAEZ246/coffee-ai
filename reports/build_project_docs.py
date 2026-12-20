from pathlib import Path
from datetime import date
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pptx import Presentation
from pptx.util import Inches as PInches, Pt as PPt
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"
OUT.mkdir(exist_ok=True)
INK = "252820"
PAPER = "F7F7F4"
ACCENT = "BC7849"
GREEN = "6D8C72"
MUTED = "77796F"
TODAY = "20 Desember 2026"

def evaluation_state():
    report = json.loads((ROOT / "data" / "retrieval_eval_report.json").read_text(encoding="utf-8"))
    report["knowledge_count"] = len(list((ROOT / "data" / "knowledge").glob("*.md")))
    return report

def fmt_metric(value, digits=3):
    return f"{value:.{digits}f}".replace(".", ",")

def shade(cell, color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), color); tcpr.append(shd)

def set_cell_text(cell, text, bold=False, color=INK, size=9):
    cell.text = ""
    p = cell.paragraphs[0]
    r = p.add_run(text); r.bold = bold; r.font.name = "Aptos"; r.font.size = Pt(size); r.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

def setup_doc():
    d = Document()
    sec = d.sections[0]
    sec.top_margin = Inches(.7); sec.bottom_margin = Inches(.65); sec.left_margin = Inches(.8); sec.right_margin = Inches(.8)
    normal = d.styles["Normal"]; normal.font.name = "Aptos"; normal.font.size = Pt(10); normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(5)
    for style_name, size, col in [("Title",32,INK),("Heading 1",19,INK),("Heading 2",13,ACCENT)]:
        s=d.styles[style_name]; s.font.name="Georgia" if style_name=="Title" else "Aptos Display"; s.font.size=Pt(size); s.font.bold=True; s.font.color.rgb=RGBColor.from_string(col)
    header = sec.header.paragraphs[0]; header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    rr=header.add_run("coffe.ai   /   LAPORAN PROYEK"); rr.font.name="Aptos"; rr.font.size=Pt(8); rr.font.bold=True; rr.font.color.rgb=RGBColor.from_string(GREEN)
    footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    fr=footer.add_run("Coffee AI  •  "); fr.font.size=Pt(8); fr.font.color.rgb=RGBColor.from_string(MUTED)
    fld=OxmlElement("w:fldSimple"); fld.set(qn("w:instr"),"PAGE"); footer._p.append(fld)
    return d

def add_bullet(d, text):
    p=d.add_paragraph(style="List Bullet"); p.paragraph_format.space_after=Pt(3); p.add_run(text); return p

def make_report():
    evaluation = evaluation_state()
    providers = evaluation["providers"]
    note_count = evaluation["knowledge_count"]
    question_count = evaluation["question_count"]
    answerable = providers["e5"]["answerable_questions"]
    unanswerable = providers["e5"]["unanswerable_questions"]
    d=setup_doc()
    p=d.add_paragraph(); p.paragraph_format.space_before=Pt(44)
    r=p.add_run("COFFEE KNOWLEDGE  /  PROJECT BRIEF"); r.bold=True; r.font.size=Pt(9); r.font.color.rgb=RGBColor.from_string(ACCENT)
    p=d.add_paragraph(style="Title"); p.paragraph_format.space_after=Pt(7); p.add_run("coffe.ai")
    p=d.add_paragraph(); r=p.add_run("Asisten kopi dengan jawaban bersumber"); r.font.size=Pt(17); r.font.color.rgb=RGBColor.from_string(GREEN)
    p=d.add_paragraph(); p.paragraph_format.space_before=Pt(15); p.add_run(f"Laporan produk dan teknis  •  {TODAY}").font.color.rgb=RGBColor.from_string(MUTED)
    d.add_paragraph("Ringkasan implementasi aplikasi web lokal, basis pengetahuan kopi, retrieval, sitasi, dan evaluasi.")
    d.add_paragraph()
    t=d.add_table(rows=1, cols=3); t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for cell, value in zip(t.rows[0].cells, [("52","dokumen pengetahuan"),("21","ringkasan tambahan"),("40","pertanyaan benchmark")]):
        num,label=value; shade(cell,INK); cell.text=""
        p=cell.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        a=p.add_run(num+"\n"); a.bold=True; a.font.size=Pt(19); a.font.color.rgb=RGBColor.from_string("E5BD8D")
        b=p.add_run(label); b.font.size=Pt(8); b.font.color.rgb=RGBColor.from_string("F7F7F4")

    d.add_heading("Ringkasan eksekutif", level=1)
    d.add_paragraph("coffe.ai adalah asisten kopi berbasis retrieval-augmented generation (RAG): sistem mencari potongan sumber terlebih dahulu, lalu model menyusun jawaban dengan rujukan. Produk menyediakan chat web lokal, riwayat percakapan, pustaka sumber, unggah dokumen, sitasi inline, dan pratinjau sumber.")
    d.add_paragraph("UI memakai identitas editorial yang hangat: latar krem, tinta hijau arang, aksen terakota, ikon vektor, serta wordmark serif “coffe” dengan “ai” sans-serif.")

    d.add_heading("Tujuan dan cakupan", level=1)
    add_bullet(d,"Membantu pengguna mencari panduan kopi melalui percakapan berbahasa alami.")
    add_bullet(d,"Menautkan jawaban ke metadata sumber agar klaim dapat diperiksa.")
    add_bullet(d,"Mendukung koleksi lokal berupa catatan Markdown, PDF, dan TXT.")
    add_bullet(d,"Mempertahankan Telegram sebagai kanal terpisah dari UI web.")

    d.add_heading("Alur sistem", level=1)
    t=d.add_table(rows=1, cols=5); t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for c,txt in zip(t.rows[0].cells,["Pertanyaan","Normalisasi typo","Cari sumber","Susun jawaban","Sitasi + UI"]):
        shade(c,"EDEDE7"); set_cell_text(c,txt,True,INK,8)
    d.add_paragraph("Embedding multilingual-e5-base dipakai konsisten: passage: untuk dokumen dan query: untuk pertanyaan. Retrieval menggabungkan hasil dense dengan BM25; ambang relevansi membantu sistem menolak konteks yang lemah. ChromaDB menyimpan potongan dan metadata.")

    d.add_heading("Fitur yang tersedia", level=1)
    add_bullet(d,"Chat dengan riwayat tersimpan, judul otomatis, serta aksi pin, rename, hapus, dan chat baru.")
    add_bullet(d,"Jawaban Markdown: tebal, miring, heading, daftar, kode, dan tabel; sitasi bernomor tetap interaktif.")
    add_bullet(d,"Pustaka dipaginasi 10 dokumen per halaman, bisa dicari, dan menampilkan topik, tahun, potongan, serta tautan.")
    add_bullet(d,"Unggah PDF/Markdown/TXT dengan metadata bibliografi; PDF diindeks per halaman.")
    add_bullet(d,"21 ringkasan tambahan memperluas cakupan fermentasi, cold brew, sangrai, karat daun, agroforestri, pengeringan, dan kimia kopi.")

    d.add_heading("Korpus dan sumber", level=1)
    d.add_paragraph("Direktori data/knowledge berisi 52 catatan Markdown. Ringkasan ditulis dengan atribusi dan tautan, bukan salinan penuh dari sumber berhak cipta. Metadata setiap catatan mencakup judul, penulis/lembaga, tahun, penerbit, URL, topik, serta label halaman/bagian bila tersedia. Koleksi Chroma yang aktif terakhir teramati berisi 89 potongan.")

    d.add_heading("Evaluasi retrieval", level=1)
    d.add_paragraph(f"Benchmark terbaru memiliki {question_count} pertanyaan berlabel: {answerable} dapat dijawab dan {unanswerable} seharusnya ditolak. Seluruh {note_count} ringkasan yang ada di data/knowledge diindeks sebelum pengujian. Ambang F1 dipilih dari benchmark yang sama, sehingga hasil abstain perlu dikonfirmasi pada data holdout.")
    table=d.add_table(rows=1, cols=5); table.alignment=WD_TABLE_ALIGNMENT.CENTER
    for c,txt in zip(table.rows[0].cells,["Model","Hit@5","MRR","Presisi ID@5","F1 abstain"]): shade(c,INK); set_cell_text(c,txt,True,"FFFFFF",8)
    for vals in [
        ["MiniLM Chroma",fmt_metric(providers["chroma"]["hit_rate_at_5"],4),fmt_metric(providers["chroma"]["mean_reciprocal_rank"],4),fmt_metric(providers["chroma"]["mean_id_precision_at_5"],4),fmt_metric(providers["chroma"]["threshold_f1_on_benchmark"],4)],
        ["multilingual-E5-base",fmt_metric(providers["e5"]["hit_rate_at_5"],4),fmt_metric(providers["e5"]["mean_reciprocal_rank"],4),fmt_metric(providers["e5"]["mean_id_precision_at_5"],4),fmt_metric(providers["e5"]["threshold_f1_on_benchmark"],4)],
    ]:
        cells=table.add_row().cells
        for c,txt in zip(cells,vals): set_cell_text(c,txt,False,INK,8)
    d.add_paragraph("Hit@5 mengukur apakah sumber acuan ditemukan di lima hasil teratas; MRR memberi nilai lebih tinggi saat sumber muncul lebih awal; Presisi ID@5 mengukur proporsi hasil top-5 yang cocok dengan ID acuan; F1 abstain menilai keputusan menjawab atau menolak.")

    d.add_heading("Batasan dan pekerjaan lanjutan", level=1)
    add_bullet(d,f"Benchmark kini mencakup {note_count} catatan; set 40 pertanyaan tetap kecil dan ambang dikalibrasi pada set yang sama.")
    add_bullet(d,"Presisi berbasis ID sumber bukan penilaian bahwa setiap klaim jawaban didukung secara semantik.")
    add_bullet(d,"Ambang relevansi dikalibrasi pada set kecil; tambah pertanyaan di luar domain dan pertanyaan ambigu.")
    add_bullet(d,"UI admin ditujukan untuk localhost dan belum memiliki autentikasi.")
    add_bullet(d,"Langkah berikut yang disarankan: uji pada pertanyaan holdout yang tidak dipakai untuk memilih ambang, tinjau kesalahan, dan ukur dukungan semantik jawaban.")

    d.add_heading("Menjalankan aplikasi", level=1)
    d.add_paragraph("Dari folder proyek: uv run python web_app.py  •  URL lokal: http://127.0.0.1:8000")

    d.add_heading("Rujukan terpilih", level=1)
    refs=[
      ("World Coffee Research, katalog varietas","https://varieties.worldcoffeeresearch.org/"),
      ("FAO, Arabica Coffee Manual: harvesting and processing","https://www.fao.org/4/ae939e/ae939e08.htm"),
      ("ITC, The Coffee Guide (2021)","https://www.intracen.org/sites/default/files/uploadedFiles/intracenorg/Content/Publications/ITC_Coffee_4th_Report_20210930_web_pages.pdf"),
      ("Schmieder et al. (2023), espresso extraction kinetics","https://doi.org/10.3390/foods12152871"),
      ("Ferreira et al. (2023), coffee fermentation review","https://doi.org/10.1016/j.foodres.2023.112793"),
      ("Giacalone et al. (2019), roasting defects","https://doi.org/10.1016/j.foodqual.2018.03.009"),
    ]
    for name,url in refs: add_bullet(d,f"{name} — {url}")
    path=OUT/"coffe_ai_laporan.docx"; d.save(path); return path

def make_deck():
    evaluation = evaluation_state()
    providers = evaluation["providers"]
    note_count = evaluation["knowledge_count"]
    question_count = evaluation["question_count"]
    answerable = providers["e5"]["answerable_questions"]
    unanswerable = providers["e5"]["unanswerable_questions"]
    prs=Presentation(); prs.slide_width=PInches(13.333); prs.slide_height=PInches(7.5)
    blank=prs.slide_layouts[6]
    def rgb(h): return PRGB.from_string(h)
    def bg(slide, color=PAPER):
        slide.background.fill.solid(); slide.background.fill.fore_color.rgb=rgb(color)
    def text(slide,x,y,w,h,txt,size=18,color=INK,bold=False,font="Aptos",align=None):
        box=slide.shapes.add_textbox(PInches(x),PInches(y),PInches(w),PInches(h)); tf=box.text_frame; tf.clear(); tf.word_wrap=True
        p=tf.paragraphs[0]; p.text=txt; p.font.name=font; p.font.size=PPt(size); p.font.bold=bold; p.font.color.rgb=rgb(color)
        if align is not None:p.alignment=align
        return box
    def header(slide,section,num):
        text(slide,.65,.32,4,.3,"coffe.ai",16,INK,True,"Georgia")
        text(slide,9,.38,3.7,.2,section.upper(),9,GREEN,True,align=PP_ALIGN.RIGHT)
        sh=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,PInches(.65),PInches(.8),PInches(12.0),PInches(.018)); sh.fill.solid(); sh.fill.fore_color.rgb=rgb("E4E4DE"); sh.line.fill.background()
        text(slide,12.25,7.13,.4,.2,str(num),9,MUTED,False,align=PP_ALIGN.RIGHT)
    def title(slide,txt,sub=None):
        text(slide,.72,1.08,11.8,.55,txt,29,INK,True,"Georgia")
        if sub:text(slide,.75,1.72,11.4,.36,sub,12,MUTED)
    def card(slide,x,y,w,h,heading,body,accent=ACCENT):
        sh=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(x),PInches(y),PInches(w),PInches(h))
        sh.fill.solid(); sh.fill.fore_color.rgb=rgb("FFFFFF"); sh.line.color.rgb=rgb("E7E7E0")
        stripe=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,PInches(x),PInches(y),PInches(.07),PInches(h))
        stripe.fill.solid(); stripe.fill.fore_color.rgb=rgb(accent); stripe.line.fill.background()
        text(slide,x+.22,y+.17,w-.42,.35,heading,15,INK,True)
        text(slide,x+.22,y+.62,w-.45,h-.76,body,11,MUTED)
    # Cover
    s=prs.slides.add_slide(blank); bg(s,INK)
    bean=s.shapes.add_shape(MSO_SHAPE.OVAL,PInches(9.3),PInches(1.4),PInches(2.2),PInches(3.3)); bean.fill.solid(); bean.fill.fore_color.rgb=rgb("BC7849"); bean.line.fill.background(); bean.rotation=25
    text(s,.85,.8,4,.3,"COFFEE KNOWLEDGE  /  PROJECT",10,"E5BD8D",True)
    text(s,.8,2.0,7,.95,"coffe.ai",56,"F7F7F4",True,"Georgia")
    text(s,.87,3.15,6.5,.8,"Asisten kopi dengan jawaban bersumber",24,"E5BD8D",False,"Aptos Display")
    text(s,.9,5.9,7,.35,"Laporan produk dan teknis  •  19 Desember 2026",11,"C5C8BD")
    text(s,9.42,3.02,1.95,.5,"COFFEE",11,INK,True,align=PP_ALIGN.CENTER)
    # 2
    s=prs.slides.add_slide(blank); bg(s); header(s,"Gambaran",2); title(s,"Dari pertanyaan ke sumber yang bisa diperiksa","RAG mencari bahan relevan dahulu, lalu menyusun jawaban dengan sitasi.")
    steps=[("01","Tanya","Pertanyaan kopi"),("02","Temukan","E5 + BM25"),("03","Jawab","Groq, konteks sumber"),("04","Telusuri","[1] → sumber")]
    for i,(n,h,b) in enumerate(steps):
        x=.8+i*3.1; card(s,x,2.65,2.55,1.55,h,b,[ACCENT,GREEN,"8A9A78",ACCENT][i]); text(s,x+.2,4.48,2.2,.3,n,11,ACCENT,True)
        if i<3:text(s,x+2.65,3.28,.4,.3,"→",20,MUTED,True,align=PP_ALIGN.CENTER)
    text(s,.85,5.55,11.3,.65,"Prinsip: jawaban perlu menyebut rujukan yang benar-benar ditemukan; jika sumber tidak cukup, sistem dapat menolak menjawab.",15,INK)
    # 3
    s=prs.slides.add_slide(blank); bg(s); header(s,"Produk",3); title(s,"UI lokal dengan fitur inti percakapan","Palet krem, arang, hijau lembut, dan terakota.")
    card(s,.8,2.3,3.7,2.35,"Chat","Riwayat tersimpan\nJudul otomatis, pin, rename, hapus\nMarkdown + sitasi hover",ACCENT)
    card(s,4.8,2.3,3.7,2.35,"Pustaka","Pencarian dan pagination\n10 dokumen per halaman\nTautan dan metadata",GREEN)
    card(s,8.8,2.3,3.7,2.35,"Ingestion","PDF, Markdown, TXT\nMetadata bibliografi\nPDF dipecah per halaman", "8A9A78")
    text(s,.9,5.45,11.5,.45,"Akses demo lokal: http://127.0.0.1:8000",15,ACCENT,True)
    # 4
    s=prs.slides.add_slide(blank); bg(s); header(s,"Pengetahuan",4); title(s,"Korpus kopi yang terus bertambah",f"{note_count} catatan Markdown telah masuk ke evaluasi retrieval terbaru.")
    topics=[("Budidaya","varietas, naungan, iklim"),("Pascapanen","fermentasi, pengeringan, keamanan"),("Penyeduhan","cold brew, ekstraksi, espresso"),("Mutu","sensori, sangrai, penyimpanan")]
    for i,(h,b) in enumerate(topics):
        x=.8+(i%2)*6.15; y=2.35+(i//2)*1.55; card(s,x,y,5.65,1.18,h,b,[GREEN,ACCENT][i%2])
    text(s,.9,5.9,10.8,.45,"Setiap ringkasan menyimpan judul, penulis/lembaga, tahun, penerbit, URL, dan topik.",13,MUTED)
    # 5
    s=prs.slides.add_slide(blank); bg(s); header(s,"Evaluasi",5); title(s,"E5 unggul pada seluruh metrik benchmark",f"{question_count} pertanyaan: {answerable} dapat dijawab, {unanswerable} seharusnya ditolak.")
    metrics=[
        ("Hit@5",fmt_metric(providers["e5"]["hit_rate_at_5"])),
        ("MRR",fmt_metric(providers["e5"]["mean_reciprocal_rank"])),
        ("Presisi ID@5",fmt_metric(providers["e5"]["mean_id_precision_at_5"])),
        ("F1 abstain",fmt_metric(providers["e5"]["threshold_f1_on_benchmark"])),
    ]
    for i,(m,v) in enumerate(metrics):
        x=.8+i*3.05; card(s,x,2.3,2.55,1.45,m,v,GREEN); text(s,x+.25,3.95,2,.55,v,24,ACCENT,True,"Georgia")
    text(s,.9,5.15,11.3,.75,
         "Pembanding MiniLM: Hit@5 " + fmt_metric(providers["chroma"]["hit_rate_at_5"]) +
         " · MRR " + fmt_metric(providers["chroma"]["mean_reciprocal_rank"]) +
         " · Presisi ID@5 " + fmt_metric(providers["chroma"]["mean_id_precision_at_5"]) +
         " · F1 abstain " + fmt_metric(providers["chroma"]["threshold_f1_on_benchmark"]) + ".",14,INK,True)
    text(s,.9,6.0,11.4,.65,
         f"Semua {note_count} ringkasan diuji. F1 threshold dikalibrasi pada set 40 pertanyaan yang sama; presisi ID tidak mengukur dukungan semantik tiap klaim.",10,MUTED)
    # 6
    s=prs.slides.add_slide(blank); bg(s); header(s,"Batasan",6); title(s,"Yang perlu dijaga saat sistem berkembang")
    card(s,.8,2.25,5.65,1.55,"Mutu bukti","Uji ulang retrieval setelah ekspansi; tambah contoh typo, pertanyaan ambigu, dan pertanyaan di luar domain.",ACCENT)
    card(s,6.8,2.25,5.65,1.55,"Keamanan produk","UI admin hanya untuk localhost dan belum memakai autentikasi.",GREEN)
    card(s,.8,4.05,5.65,1.55,"Kualitas jawaban","Periksa apakah tiap klaim penting didukung sumber; angka ID saja belum cukup.", "8A9A78")
    card(s,6.8,4.05,5.65,1.55,"Rencana lanjut","Uji pertanyaan holdout dan evaluasi dukungan semantik klaim.",ACCENT)
    # 7
    s=prs.slides.add_slide(blank); bg(s); header(s,"Rujukan",7); title(s,"Sumber pilihan dan cara menjalankan")
    refs=["World Coffee Research · varieties.worldcoffeeresearch.org","FAO · Arabica Coffee Manual: harvesting and processing","ITC · The Coffee Guide, edisi keempat (2021)","Schmieder et al. (2023) · espresso extraction kinetics","Ferreira et al. (2023) · coffee fermentation review","Giacalone et al. (2019) · roasting defects"]
    for i,r in enumerate(refs): text(s,.9,2.15+i*.53,11.4,.35,"•  "+r,13,INK if i%2==0 else MUTED)
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(.85),PInches(5.75),PInches(11.6),PInches(.7)); sh.fill.solid(); sh.fill.fore_color.rgb=rgb(INK); sh.line.fill.background()
    text(s,1.1,5.94,11,.3,"Jalankan:  uv run python web_app.py     |     Buka:  http://127.0.0.1:8000",13,"F7F7F4",True)
    path=OUT/"coffe_ai_presentasi_revisi.pptx"; prs.save(path); return path

if __name__=="__main__":
    print(make_report())
    print(make_deck())
