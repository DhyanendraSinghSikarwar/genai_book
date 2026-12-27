"""Create every sample image, PDF and audio file used in this chapter.

All content is invented and generated here, so there is no licence problem.
    python -B make_samples.py
"""
import json
import random
import shutil
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from common import PIPER_REPO, PIPER_VOICE, SAMPLES

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FONT.format("-Bold" if bold else ""), size)


# ---------------------------------------------------------------- invoices
VENDORS = ["Asha Office Supplies", "Blue River Logistics", "Cedar Cloud Services",
           "Dune Electricals", "Evergreen Catering", "Falcon Print House"]
ITEMS = ["Paper ream", "USB cable", "Desk lamp", "Toner", "Courier fee", "Licence", "Chair", "Router"]


def invoice_data(i, rng):
    rows = []
    for name in rng.sample(ITEMS, 4):
        qty, price = rng.randint(1, 12), rng.randint(40, 900) + rng.choice([0, 0.5, 0.75])
        rows.append([name, str(qty), f"{price:.2f}", f"{qty * price:.2f}"])
    total = sum(float(r[3]) for r in rows)
    return {"vendor": VENDORS[i], "invoice_no": f"INV-{rng.randint(10000, 99999)}",
            "date": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "total": f"{total:.2f}", "rows": rows}


def draw_invoice(d):
    img = Image.new("RGB", (900, 700), "white")
    g = ImageDraw.Draw(img)
    g.text((40, 30), d["vendor"], font=font(34, True), fill="black")
    g.text((40, 90), f"Invoice No: {d['invoice_no']}", font=font(20), fill="black")
    g.text((40, 120), f"Date: {d['date']}", font=font(20), fill="black")
    xs = [40, 380, 500, 680, 860]
    y = 190
    for r, row in enumerate([["Item", "Qty", "Price", "Amount"]] + d["rows"]):
        for c, value in enumerate(row):
            g.rectangle([xs[c], y, xs[c + 1], y + 45], outline="black", width=1)
            g.text((xs[c] + 10, y + 10), value, font=font(19, r == 0), fill="black")
        y += 45
    g.text((500, y + 30), "TOTAL:", font=font(24, True), fill="black")
    g.text((680, y + 30), d["total"], font=font(24, True), fill="black")
    g.text((40, 620), "Payment due within 30 days. Thank you.", font=font(17), fill="black")
    return img


def degrade(img, rng, level):
    """A cheap imitation of a phone photo: shrink, blur, tilt, noise, JPEG."""
    scale, blur, angle, noise, quality = {
        "medium": (0.6, 0.6, 1.5, 10, 45), "hard": (0.45, 0.9, 3.0, 22, 30)}[level]
    small = img.resize((int(img.width * scale), int(img.height * scale)))
    small = small.filter(ImageFilter.GaussianBlur(blur))
    small = small.rotate(rng.choice([-angle, angle]), expand=True, fillcolor=(235, 232, 225))
    a = np.asarray(small).astype(np.float32)
    a += np.random.default_rng(rng.randint(0, 10**6)).normal(0, noise, a.shape)
    out = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    path = SAMPLES / "_tmp.jpg"
    out.save(path, quality=quality)
    out = Image.open(path).convert("RGB")
    path.unlink()
    return out


def make_invoices():
    rng = random.Random(14)
    truth = {}
    for i in range(6):
        d = invoice_data(i, rng)
        clean = draw_invoice(d)
        clean.save(SAMPLES / f"invoice{i}_clean.png")
        for level in ("medium", "hard"):
            degrade(clean, rng, level).save(SAMPLES / f"invoice{i}_{level}.png")
        truth[f"invoice{i}"] = d
    (SAMPLES / "invoices.json").write_text(json.dumps(truth, indent=1))


# ---------------------------------------------------------------- report pages
TABLES = [
    ("Travel policy limits", ["Grade", "Hotel per night", "Meals per day"],
     [["A", "4500", "900"], ["B", "6000", "1200"], ["C", "8500", "1500"]]),
    ("Support desk results", ["Quarter", "Tickets", "Solved first time"],
     [["Q1", "1840", "61%"], ["Q2", "2105", "58%"], ["Q3", "1990", "67%"]]),
    ("Office energy use", ["Office", "kWh", "Cost"],
     [["Pune", "42100", "358000"], ["Indore", "18800", "160000"], ["Kochi", "23900", "203000"]]),
    ("Laptop refresh plan", ["Team", "Laptops", "Year"],
     [["Data", "34", "2027"], ["Finance", "18", "2028"], ["Sales", "57", "2027"]]),
]
CHARTS = [
    ("Revenue by region", ["North", "South", "East", "West"], [42, 77, 31, 55], "crore"),
    ("Hiring by year", ["2023", "2024", "2025", "2026"], [120, 90, 160, 210], "people"),
    ("Cloud spend by month", ["Jul", "Aug", "Sep", "Oct"], [18, 22, 35, 27], "lakh"),
    ("Defects by product", ["Atlas", "Beacon", "Comet", "Delta"], [14, 6, 25, 9], "open bugs"),
]


def table_page(title, header, rows):
    img = Image.new("RGB", (800, 1000), "white")
    g = ImageDraw.Draw(img)
    g.text((50, 50), title, font=font(36, True), fill="black")
    g.text((50, 130), "Figures approved by the department head.", font=font(20), fill="black")
    y = 220
    for r, row in enumerate([header] + rows):
        for c, value in enumerate(row):
            x = 50 + c * 235
            g.rectangle([x, y, x + 235, y + 60], outline="black", fill="#e8eef7" if r == 0 else "white")
            g.text((x + 10, y + 18), value, font=font(19, r == 0), fill="black")
        y += 60
    return img


def chart_page(title, labels, values, unit, show_values):
    img = Image.new("RGB", (800, 1000), "white")
    g = ImageDraw.Draw(img)
    g.text((50, 50), title, font=font(36, True), fill="black")
    g.text((50, 130), f"Unit: {unit}.", font=font(20), fill="black")
    base, top = 800, max(values)
    g.line([60, base, 750, base], fill="black", width=2)
    for i, (label, v) in enumerate(zip(labels, values)):
        x, h = 100 + i * 165, int(520 * v / top)
        g.rectangle([x, base - h, x + 100, base], fill=["#4472c4", "#ed7d31", "#70ad47", "#7030a0"][i])
        g.text((x + 20, base + 15), label, font=font(22), fill="black")
        if show_values:
            g.text((x + 30, base - h - 32), str(v), font=font(22, True), fill="black")
    return img


def make_report():
    pages = [table_page(*t) for t in TABLES]
    pages += [chart_page(*c, show_values=i < 2) for i, c in enumerate(CHARTS)]
    for i, page in enumerate(pages):
        page.save(SAMPLES / f"page{i}.png")
    # (question, correct page, answer, kind of evidence needed)
    qa = [
        ("What is the hotel limit per night for grade B?", 0, "6000", "table"),
        ("How much can a grade C employee spend on meals per day?", 0, "1500", "table"),
        ("How many support tickets were there in Q2?", 1, "2105", "table"),
        ("What share of tickets was solved first time in Q3?", 1, "67", "table"),
        ("How many kWh did the Indore office use?", 2, "18800", "table"),
        ("What did electricity cost in Kochi?", 2, "203000", "table"),
        ("How many laptops does the Sales team get?", 3, "57", "table"),
        ("In which year is Finance due for new computers?", 3, "2028", "table"),
        ("What was revenue in the South region?", 4, "77", "chart with labels"),
        ("Which region earned the least?", 4, "east", "chart with labels"),
        ("How many people were hired in 2025?", 5, "160", "chart with labels"),
        ("In which year did we recruit the most staff?", 5, "2026", "chart with labels"),
        ("In which month was cloud spend highest?", 6, "sep", "bar height only"),
        ("In which month was cloud spend lowest?", 6, "jul", "bar height only"),
        ("Which product has the most open bugs?", 7, "comet", "bar height only"),
        ("Which product has the fewest defects?", 7, "beacon", "bar height only"),
    ]
    (SAMPLES / "report_qa.json").write_text(json.dumps(qa, indent=1))


# ---------------------------------------------------------------- picture set for CLIP
def picture(kind, seed):
    rng = random.Random(seed)
    img = Image.new("RGB", (448, 448), "white")
    g = ImageDraw.Draw(img)
    colour = rng.choice(["#4472c4", "#ed7d31", "#70ad47", "#c00000"])
    if kind == "bar chart":
        g.line([40, 400, 420, 400], fill="black", width=3)
        g.line([40, 40, 40, 400], fill="black", width=3)
        for i in range(5):
            g.rectangle([60 + i * 72, 400 - rng.randint(60, 340), 110 + i * 72, 400], fill=colour)
    elif kind == "pie chart":
        start = 0
        for i, share in enumerate([rng.randint(60, 140), rng.randint(60, 120), 80, None]):
            end = 360 if share is None else start + share
            g.pieslice([60, 60, 390, 390], start, end, fill=["#4472c4", "#ed7d31", "#70ad47", "#ffc000"][i])
            start = end
    elif kind == "line chart":
        g.line([40, 400, 420, 400], fill="black", width=3)
        g.line([40, 40, 40, 400], fill="black", width=3)
        pts = [(60 + i * 60, rng.randint(80, 360)) for i in range(7)]
        g.line(pts, fill=colour, width=6)
        for x, y in pts:
            g.ellipse([x - 7, y - 7, x + 7, y + 7], fill=colour)
    elif kind == "table":
        for r in range(8):
            for c in range(4):
                g.rectangle([30 + c * 97, 60 + r * 42, 127 + c * 97, 102 + r * 42], outline="black")
                g.text((40 + c * 97, 72 + r * 42), str(rng.randint(10, 9999)), font=font(16), fill="black")
    elif kind == "invoice":
        d = invoice_data(rng.randint(0, 5), rng)
        img = draw_invoice(d).resize((448, 348))
        canvas = Image.new("RGB", (448, 448), "white")
        canvas.paste(img, (0, 50))
        return canvas
    elif kind == "stop sign":
        import math
        pts = [(224 + 170 * math.cos(math.pi / 8 + i * math.pi / 4),
                224 + 170 * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]
        g.rectangle([0, 0, 448, 448], fill=rng.choice(["#9fc5e8", "#d9ead3", "#eeeeee"]))
        g.polygon(pts, fill="#cc0000", outline="white", width=10)
        g.text((118, 190), "STOP", font=font(70, True), fill="white")
    return img


KINDS = ["bar chart", "pie chart", "line chart", "table", "invoice", "stop sign"]


def make_pictures():
    for i, kind in enumerate(KINDS):
        for j in range(3):
            picture(kind, 100 * i + j).save(SAMPLES / f"pic_{kind.replace(' ', '-')}_{j}.png")


# ---------------------------------------------------------------- PDF with a table
def make_pdf():
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    rows = [["Plan", "Users", "Storage (GB)", "Price per month"], ["Starter", "5", "50", "1,200"],
            ["Team", "25", "500", "4,800"], ["Business", "100", "2,000", "15,500"],
            ["Enterprise", "Unlimited", "10,000", "52,000"]]
    (SAMPLES / "plans_truth.json").write_text(json.dumps(rows))
    s = getSampleStyleSheet()
    table = Table(rows, style=TableStyle([("GRID", (0, 0), (-1, -1), 0.8, colors.black),
                                          ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
    body = ("All plans include daily backup and email support. Prices are in rupees and "
            "exclude tax. A yearly contract gets two months free.")
    SimpleDocTemplate(str(SAMPLES / "plans.pdf")).build([
        Paragraph("Service plans 2026", s["Title"]), Paragraph(body, s["BodyText"]), Spacer(1, 18),
        Paragraph("Price list", s["Heading2"]), table, Spacer(1, 18),
        Paragraph("Cancellation", s["Heading2"]),
        Paragraph("You may cancel with thirty days notice.", s["BodyText"])])
    # the same page as a picture: a "scan" with no text layer
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(SAMPLES / "plans.pdf"),
                    str(SAMPLES / "plans_scan")], check=True) if shutil.which("pdftoppm") else None
    if not (SAMPLES / "plans_scan.png").exists():
        import pypdfium2 as pdfium
        pdfium.PdfDocument(str(SAMPLES / "plans.pdf"))[0].render(scale=150 / 72).to_pil().save(
            SAMPLES / "plans_scan.png")


# ---------------------------------------------------------------- audio
SENTENCES = [
    "Please transfer fifteen thousand rupees to account number four seven two nine.",
    "My order has not arrived and the tracking page shows no update since Monday.",
    "Can you move the meeting with Priya to Thursday at half past three?",
    "The server returned error code five hundred and three after the deployment.",
    "I want to cancel my subscription but keep the data until the end of March.",
    "What is the hotel limit per night for grade B employees?",
    "The invoice total is one thousand two hundred and four rupees and fifty paise.",
    "Do not approve the refund until the manager has checked the photographs.",
]


def write_wav(path, samples, rate=16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        return data.astype(np.float32) / 32768, w.getframerate()


def resample(x, src, dst=16000):
    from scipy.signal import resample_poly
    g = np.gcd(src, dst)
    return resample_poly(x, dst // g, src // g).astype(np.float32)


def piper_voice():
    from huggingface_hub import hf_hub_download
    from piper_tts import PiperVoice
    model = hf_hub_download(PIPER_REPO, PIPER_VOICE)
    hf_hub_download(PIPER_REPO, PIPER_VOICE + ".json")
    return PiperVoice.load(model)


def say_piper(voice, text):
    from piper_tts import SynthesisConfig
    # both noise scales at zero: the same text gives the same audio on every run
    chunks = list(voice.synthesize(text, SynthesisConfig(noise_scale=0.0, noise_w_scale=0.0)))
    return np.concatenate([c.audio_float_array for c in chunks]), chunks[0].sample_rate


def say_espeak(text, path):
    subprocess.run(["espeak-ng", "-v", "en-us", "-s", "165", "-w", str(path), text], check=True)
    return read_wav(path)


def add_noise(x, snr_db, seed=0):
    noise = np.random.default_rng(seed).normal(0, 1, len(x)).astype(np.float32)
    noise *= np.sqrt(np.mean(x**2) / (10 ** (snr_db / 10)) / np.mean(noise**2))
    return x + noise


def make_audio():
    voice = piper_voice()
    for i, text in enumerate(SENTENCES):
        x, rate = say_piper(voice, text)
        x = resample(x, rate)
        write_wav(SAMPLES / f"say{i}_clean.wav", x)
        for snr in (10, 0):
            write_wav(SAMPLES / f"say{i}_snr{snr}.wav", add_noise(x, snr, i))
    # one utterance with a thinking pause in the middle, for turn detection
    silence = lambda ms: np.zeros(int(16 * ms), dtype=np.float32)
    first, rate = say_piper(voice, "I would like to book a room for")
    second, rate = say_piper(voice, "three nights starting on Friday.")
    turn = np.concatenate([silence(300), resample(first, rate), silence(600),
                           resample(second, rate), silence(1500)])
    write_wav(SAMPLES / "turn_with_pause.wav", turn)
    (SAMPLES / "sentences.json").write_text(json.dumps(SENTENCES))


# ---------------------------------------------------------------- half-finished sentences
# (full sentence, number of words after which the speaker is clearly not done)
CUT_AT = [("I would like to book a room for three nights starting on Friday.", 8),
          ("Can you send the invoice to my manager before the end of the day?", 7),
          ("The package was delivered to the wrong address because of a typing mistake.", 6),
          ("I want to change my flight from Monday morning to Tuesday evening.", 7)]


def make_turn_clips():
    """Cut real word boundaries out of a full sentence, so a fragment keeps the
    intonation of someone who is still talking."""
    from faster_whisper import WhisperModel

    from common import ASR_MEDIUM
    asr, voice = WhisperModel(ASR_MEDIUM, device="cpu", compute_type="int8"), piper_voice()
    for i, (text, words) in enumerate(CUT_AT):
        x, rate = say_piper(voice, text)
        x = resample(x, rate)
        segments, _ = asr.transcribe(x, language="en", word_timestamps=True, temperature=0.0)
        end = [w for s in segments for w in s.words][words - 1].end
        tail = np.zeros(3200, dtype=np.float32)                    # 200 ms of silence
        write_wav(SAMPLES / f"turn{i}_cut.wav", np.concatenate([x[:int(end * 16000)], tail]))
        write_wav(SAMPLES / f"turn{i}_full.wav", np.concatenate([x, tail]))


if __name__ == "__main__":
    SAMPLES.mkdir(exist_ok=True)
    make_invoices()
    make_report()
    make_pictures()
    make_pdf()
    make_audio()
    make_turn_clips()
    size = sum(f.stat().st_size for f in SAMPLES.iterdir()) / 1e6
    print(f"{len(list(SAMPLES.iterdir()))} files, {size:.1f} MB in {SAMPLES.name}/")
