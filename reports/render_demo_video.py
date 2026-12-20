"""Render the coffe.ai product demo as a short, captioned MP4."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "demo_assets"
W, H, FPS = 1280, 720, 24
INK="#252820"; PAPER="#F7F7F4"; ACCENT="#BC7849"; GREEN="#6D8C72"; MUTED="#8A8C83"; WHITE="#FFFFFF"; PALE="#E5BD8D"
FONT="/Windows/Fonts/arial.ttf"
FONT_BOLD="/Windows/Fonts/arialbd.ttf"
FONT_SERIF="/Windows/Fonts/georgia.ttf"
FONT_SERIF_BOLD="/Windows/Fonts/georgiab.ttf"

def font(size, kind="regular"):
    path={"regular":FONT,"bold":FONT_BOLD,"serif":FONT_SERIF,"serif_bold":FONT_SERIF_BOLD}[kind]
    return ImageFont.truetype(path,size)

def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box,radius=radius,fill=fill,outline=outline,width=width)

def wrapped(draw,text,fnt,width):
    words=text.split(); lines=[]; line=""
    for word in words:
        trial=(line+" "+word).strip()
        if draw.textbbox((0,0),trial,font=fnt)[2] <= width or not line: line=trial
        else: lines.append(line); line=word
    if line: lines.append(line)
    return lines

def text_block(draw,xy,text,size,color,kind="regular",width=260,leading=8):
    x,y=xy; f=font(size,kind)
    for line in wrapped(draw,text,f,width):
        draw.text((x,y),line,font=f,fill=color); y += size+leading
    return y

def bean_cup(draw,cx,cy,scale=1,color=PALE):
    w=104*scale; h=95*scale; x=cx-w/2; y=cy-h/2
    draw.rounded_rectangle((x+8*scale,y+34*scale,x+78*scale,y+78*scale),radius=12*scale,outline=color,width=max(2,int(4*scale)))
    draw.arc((x+68*scale,y+39*scale,x+102*scale,y+72*scale),270,90,fill=color,width=max(2,int(4*scale)))
    draw.line((x+3*scale,y+82*scale,x+88*scale,y+82*scale),fill=color,width=max(2,int(4*scale)))
    for dx in (26,46,66):
        draw.arc((x+dx*scale,y,x+(dx+14)*scale,y+29*scale),90,270,fill=ACCENT,width=max(2,int(3*scale)))

def base(section=None):
    im=Image.new("RGB",(W,H),PAPER); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,9),fill=ACCENT)
    if section:
        d.text((50,30),"coffe.ai",font=font(23,"serif_bold"),fill=INK)
        d.text((1010,39),section.upper(),font=font(12,"bold"),fill=GREEN)
        d.line((50,76,1230,76),fill="#E4E4DE",width=2)
    return im,d

def screenshot_scene(path, section, heading, copy, kicker, progress):
    im=Image.new("RGB",(W,H),INK)
    shot=Image.open(path).convert("RGB")
    # Keep the real app readable; use a gentle 1% camera drift without cropping content.
    target_h=700
    target_w=round(shot.width*target_h/shot.height)
    shot=shot.resize((target_w,target_h),Image.Resampling.LANCZOS)
    im.paste(shot,(0,10))
    panel=ImageDraw.Draw(im)
    panel.rectangle((target_w,0,W,H),fill=INK)
    panel.text((target_w+25,28),"coffe.ai",font=font(21,"serif_bold"),fill=WHITE)
    panel.text((target_w+25,86),kicker.upper(),font=font(11,"bold"),fill=PALE)
    y=text_block(panel,(target_w+25,118),heading,24,WHITE,"serif_bold",W-target_w-50,8)
    panel.line((target_w+25,y+10,W-24,y+10),fill="#4D5147",width=1)
    text_block(panel,(target_w+25,y+34),copy,16,"#D5D7CF","regular",W-target_w-50,9)
    panel.text((target_w+25,H-45),section.upper(),font=font(10,"bold"),fill=GREEN)
    return im

def info_scene(section,heading,sub,items,progress):
    im,d=base(section); d.text((54,111),heading,font=font(34,"serif_bold"),fill=INK)
    text_block(d,(57,164),sub,16,MUTED,"regular",1120,7)
    y0=245
    cols=2 if len(items)>2 else len(items)
    card_w=540 if cols==2 else 350
    gap=34 if cols==2 else 24
    total=cols*card_w+(cols-1)*gap; start=(W-total)//2
    for i,(title,body,accent) in enumerate(items):
        row=i//cols; col=i%cols; x=start+col*(card_w+gap); y=y0+row*155
        rounded(d,(x,y,x+card_w,y+128),17,WHITE,"#E7E7E0",2)
        d.rounded_rectangle((x,y,x+9,y+128),radius=4,fill=accent)
        d.text((x+26,y+21),title,font=font(21,"bold"),fill=INK)
        text_block(d,(x+26,y+57),body,15,MUTED,"regular",card_w-50,6)
    return im

def pipeline_scene(progress):
    im,d=base("ALUR RAG"); d.text((54,111),"Dari pertanyaan ke jawaban bersumber",font=font(34,"serif_bold"),fill=INK)
    text_block(d,(57,164),"RAG mencari bukti dari pustaka sebelum model menulis jawaban.",16,MUTED,width=1120)
    stages=[("01","TANYA","Bahasa sehari-hari"),("02","RETRIEVAL","E5 + pencarian kata"),("03","GENERASI","Jawaban dari konteks"),("04","RUJUKAN","Nomor ke sumber")]
    x0=52; y=285; boxw=260; gap=44
    for i,(num,label,desc) in enumerate(stages):
        x=x0+i*(boxw+gap)
        rounded(d,(x,y,x+boxw,y+176),18,WHITE,"#E7E7E0",2)
        d.ellipse((x+21,y+19,x+62,y+60),fill=ACCENT if i in (0,3) else GREEN)
        d.text((x+32,y+27),num,font=font(14,"bold"),fill=WHITE)
        d.text((x+22,y+78),label,font=font(15,"bold"),fill=INK)
        text_block(d,(x+22,y+111),desc,14,MUTED,width=boxw-44,leading=5)
        if i<3:
            d.line((x+boxw+8,y+87,x+boxw+gap-8,y+87),fill=ACCENT,width=3)
            d.polygon([(x+boxw+gap-8,y+87),(x+boxw+gap-19,y+80),(x+boxw+gap-19,y+94)],fill=ACCENT)
    rounded(d,(185,520,1095,608),15,INK)
    d.text((215,542),"Jika bukti relevan tidak cukup, sistem memilih untuk tidak mengarang jawaban.",font=font(18,"bold"),fill=WHITE)
    return im

def metrics_scene(progress):
    im,d=base("EVALUASI"); d.text((54,111),"Performa retrieval yang tercatat",font=font(34,"serif_bold"),fill=INK)
    text_block(d,(57,164),"Benchmark 40 pertanyaan saat korpus berisi 31 ringkasan.",16,MUTED,width=1120)
    metrics=[("HIT@5","1,000"),("MRR","0,894"),("PRESISI ID@5","0,549"),("F1 ABSTAIN","1,000")]
    for i,(label,value) in enumerate(metrics):
        x=54+i*300
        rounded(d,(x,252,x+270,410),18,WHITE,"#E7E7E0",2)
        d.text((x+23,278),label,font=font(13,"bold"),fill=GREEN)
        d.text((x+23,316),value,font=font(37,"serif_bold"),fill=ACCENT)
    rounded(d,(55,461,1225,606),16,"#EFEFE9")
    text_block(d,(82,482),"Cakupan kini 52 catatan. Dua puluh satu ringkasan tambahan belum diuji ulang; angka ini perlu dibaca sebagai hasil benchmark sebelumnya.",17,INK,"regular",1100,8)
    return im

def build_frames():
    chat=ASSETS/"chat-rag.png"; library=ASSETS/"library.png"
    scenes=[
      (6,lambda p: title_scene(p)),
      (10,lambda p:screenshot_scene(chat,"Contoh tanya jawab","Tanya dengan bahasa biasa","Contoh: “Apa perbedaan proses natural dan washed?” Sistem mengambil potongan pengetahuan yang paling relevan.","01  /  CHAT",p)),
      (10,lambda p:screenshot_scene(chat,"Jawaban + bukti","Jawaban disertai rujukan","Sitasi [1] dan [2] tertaut ke sumber. Rujukan juga menampilkan judul dan bagian dokumen untuk diperiksa.","02  /  SITASI",p)),
      (10,lambda p:screenshot_scene(library,"Pustaka kopi","Sumber tersusun dan bisa ditelusuri","Pustaka memuat 52 dokumen, 89 potongan teks, pencarian, dan pagination 10 dokumen per halaman.","03  /  PUSTAKA",p)),
      (9,lambda p:pipeline_scene(p)),
      (10,lambda p:metrics_scene(p)),
      (8,lambda p:info_scene("FITUR & LANGKAH LANJUT","Satu aplikasi, beberapa alur kerja","Chat baru, riwayat dan judul otomatis, pin/rename/hapus, pustaka, unggah dokumen, serta dukungan bot Telegram.",[
        ("Basis pengetahuan","52 ringkasan kopi dengan metadata dan tautan sumber.",ACCENT),
        ("Model & pencarian","Multilingual E5, dense retrieval, BM25, dan ambang relevansi.",GREEN),
        ("Catatan evaluasi","Ulangi benchmark setelah korpus bertambah dan nilai dukungan klaim.", "#8A9A78"),
        ("Akses","UI saat ini ditujukan untuk penggunaan lokal.",ACCENT)
      ],p)),
    ]
    return scenes

def title_scene(progress):
    im=Image.new("RGB",(W,H),INK); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,10),fill=ACCENT)
    bean_cup(d,975,340,1.45,PALE)
    d.text((92,118),"DEMO PRODUK  /  60 DETIK",font=font(14,"bold"),fill=GREEN)
    d.text((84,215),"coffe",font=font(78,"serif_bold"),fill=WHITE)
    d.text((286,218),".",font=font(78,"serif_bold"),fill=ACCENT)
    d.text((324,232),"ai",font=font(54,"bold"),fill=GREEN)
    d.text((94,337),"Asisten kopi dengan jawaban bersumber",font=font(27,"bold"),fill=PALE)
    text_block(d,(97,405),"Dari pertanyaan singkat ke jawaban yang bisa ditelusuri.",19,"#D5D7CF",width=690,leading=10)
    d.text((96,650),"COFFEE AI  •  RAG DEMONSTRATION",font=font(11,"bold"),fill=MUTED)
    return im

def main():
    out=Path(__file__).resolve().parent/"coffe_ai_demo.mp4"
    writer=imageio_ffmpeg.write_frames(
        str(out),(W,H),fps=FPS,codec="libx264",pix_fmt_in="rgb24",pix_fmt_out="yuv420p",
        quality=8,macro_block_size=16,ffmpeg_log_level="error",
        output_params=["-movflags","+faststart","-an"]
    )
    writer.send(None)
    try:
        for seconds,draw_scene in build_frames():
            for frame_i in range(seconds*FPS):
                t=frame_i/(seconds*FPS)
                frame=draw_scene(t)
                if frame.size!=(W,H): frame=frame.resize((W,H),Image.Resampling.LANCZOS)
                # A gentle opacity ramp at the start and end of every chapter.
                alpha=min(1,t*5,(1-t)*5)
                if alpha<1:
                    frame=Image.blend(Image.new("RGB",(W,H),PAPER),frame,max(0,alpha))
                writer.send(np.asarray(frame,dtype=np.uint8))
    finally:
        writer.close()
    print(out)

if __name__=="__main__":
    main()
