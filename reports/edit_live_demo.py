"""Add a short branded opening and closing to the live Coffee AI browser recording."""
from pathlib import Path
import subprocess
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "demo_live.webm"
OUT = ROOT / "coffe_ai_demo_revised.mp4"
W, H = 1280, 720
INK, PAPER, ACCENT, GREEN, CREAM = "#252820", "#F7F7F4", "#BC7849", "#6D8C72", "#E5BD8D"
FONT = "C:/Windows/Fonts/arial.ttf"
BOLD = "C:/Windows/Fonts/arialbd.ttf"
SERIF = "C:/Windows/Fonts/georgiab.ttf"


def font(size, face="regular"):
    return ImageFont.truetype({"regular": FONT, "bold": BOLD, "serif": SERIF}[face], size)


def bean(draw, x, y, scale=1, color=CREAM):
    box = (x, y, x + 52 * scale, y + 74 * scale)
    draw.ellipse(box, fill=color)
    draw.arc((x + 12 * scale, y + 5 * scale, x + 42 * scale, y + 69 * scale), 285, 105,
             fill=INK, width=max(2, int(3 * scale)))


def write_wrapped(draw, text, xy, face, color, max_width, gap=7):
    x, y = xy
    words, line = text.split(), ""
    for word in words:
        trial = f"{line} {word}".strip()
        if draw.textbbox((0, 0), trial, font=face)[2] <= max_width or not line:
            line = trial
        else:
            draw.text((x, y), line, font=face, fill=color)
            y += face.size + gap
            line = word
    if line:
        draw.text((x, y), line, font=face, fill=color)


def make_intro():
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 10), fill=ACCENT)
    bean(d, 1045, 170, 2.0)
    d.text((92, 128), "DEMO LANGSUNG  /  RAG KOPI", font=font(14, "bold"), fill=GREEN)
    d.text((84, 208), "coffe.ai", font=font(76, "serif"), fill=PAPER)
    d.text((94, 326), "Tanya kopi. Temukan jawabannya.", font=font(29, "bold"), fill=CREAM)
    write_wrapped(d, "Empat pertanyaan dalam satu percakapan. Tiga dijawab dengan rujukan, satu di luar cakupan.",
                  (97, 394), font(19), "#D5D7CF", 770, 10)
    d.line((96, 570, 1180, 570), fill="#4D5147", width=2)
    d.text((96, 598), "PERTANYAAN REALTIME  ·  SITASI BISA DICEK  ·  DEMO 48 DETIK", font=font(12, "bold"), fill="#B8BAAF")
    return im


def make_backdrop():
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 8), fill=ACCENT)
    d.rounded_rectangle((8, 18, 928, 702), radius=18, fill="#E4E4DD")
    d.rounded_rectangle((936, 18, 1272, 702), radius=18, fill=INK)
    d.text((970, 48), "coffe.ai", font=font(27, "serif"), fill=PAPER)
    d.text((970, 111), "SATU CHAT  /  EMPAT QUERY", font=font(11, "bold"), fill=GREEN)
    d.line((970, 142, 1235, 142), fill="#4D5147", width=2)
    items = [
        ("01", "Natural vs washed"),
        ("02", "Aliran espresso"),
        ("03", "Simpan biji sangrai"),
        ("04", "Di luar topik kopi"),
    ]
    y = 174
    for number, label in items:
        d.ellipse((973, y + 1, 1000, y + 28), fill=ACCENT if number == "04" else GREEN)
        d.text((979, y + 7), number, font=font(9, "bold"), fill=PAPER)
        write_wrapped(d, label, (1012, y + 3), font(15, "bold"), PAPER, 205, 3)
        y += 71
    d.line((970, 475, 1235, 475), fill="#4D5147", width=2)
    write_wrapped(d, "RAG mencari bukti dulu, lalu menautkan sumber pada jawaban.",
                  (970, 502), font(15), "#D5D7CF", 250, 7)
    d.text((970, 649), "COFFEE KNOWLEDGE ASSISTANT", font=font(9, "bold"), fill=CREAM)
    return im


def make_outro():
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 10), fill=ACCENT)
    bean(d, 1110, 130, 1.7)
    d.text((92, 124), "coffe.ai", font=font(24, "serif"), fill=PAPER)
    d.text((84, 244), "Tanya · Cari bukti · Jawab", font=font(43, "serif"), fill=CREAM)
    write_wrapped(d, "Jawaban kopi dengan sumber yang bisa ditelusuri.",
                  (94, 331), font(23), PAPER, 950, 9)
    d.line((96, 458, 1180, 458), fill="#4D5147", width=2)
    d.text((96, 493), "Tiga pertanyaan kopi terjawab dengan rujukan.", font=font(17, "bold"), fill="#D5D7CF")
    d.text((96, 537), "Pertanyaan di luar topik ditolak dengan aman.", font=font(17, "bold"), fill="#D5D7CF")
    d.text((96, 657), "DEMO RAG  ·  LOKAL", font=font(11, "bold"), fill=GREEN)
    return im


def main():
    if not RAW.exists():
        raise FileNotFoundError(RAW)
    intro, bg, outro = (ROOT / "intro.png", ROOT / "demo_backdrop.png", ROOT / "outro.png")
    make_intro().save(intro)
    make_backdrop().save(bg)
    make_outro().save(outro)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    args = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", "24", "-t", "3", "-i", str(intro),
        "-i", str(RAW),
        "-loop", "1", "-framerate", "24", "-t", "41", "-i", str(bg),
        "-loop", "1", "-framerate", "24", "-t", "4", "-i", str(outro),
        "-filter_complex",
        "[0:v]scale=1280:720,setsar=1,format=yuv420p[intro];"
        "[1:v]scale=906:666:force_original_aspect_ratio=decrease,pad=906:666:(ow-iw)/2:(oh-ih)/2:color=#f7f7f4,setsar=1[feed];"
        "[2:v][feed]overlay=10:27:shortest=1,scale=1280:720,setsar=1,format=yuv420p[demo];"
        "[3:v]scale=1280:720,setsar=1,format=yuv420p[outro];"
        "[intro][demo][outro]concat=n=3:v=1:a=0,format=yuv420p[outv]",
        "-map", "[outv]", "-an", "-r", "24", "-c:v", "libx264", "-preset", "medium",
        "-crf", "21", "-movflags", "+faststart", str(OUT),
    ]
    subprocess.run(args, check=True)
    print(OUT)


if __name__ == "__main__":
    main()
