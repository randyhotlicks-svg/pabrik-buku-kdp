import os, json, time, random, textwrap, base64, urllib.parse, requests
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import white, HexColor

GEMINI_KEY = os.environ["GEMINI_API_KEY"].strip()
TG_TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
GAYA_FILE = "gaya_visual.txt"

def tg_api(method, data=None, files=None):
    base_tg = "".join(["https://", "api.", "telegram.org", "/bot"])
    url = f"{base_tg}{TG_TOKEN}/{method}"
    if data and "parse_mode" in data:
        del data["parse_mode"]
    if files:
        res = requests.post(url, data=data, files=files).json()
    else:
        res = requests.post(url, json=data).json()
    print(f"TG {method}:", res.get("ok"), res.get("description", ""))
    return res

def download_tg_file(file_id):
    file_info = tg_api("getFile", {"file_id": file_id})
    file_path = file_info["result"]["file_path"]
    dl_url = "".join(["https://", "api.", "telegram.org", "/file/bot", TG_TOKEN, "/", file_path])
    return base64.b64encode(requests.get(dl_url).content).decode("utf-8")

def call_gemini(parts, is_json=False):
    base_gem = "".join(["https://", "generativelanguage.", "googleapis.com", "/v1beta/models/gemini-3.5-flash-lite:generateContent?key="])
    url = f"{base_gem}{GEMINI_KEY}"
    body = {"contents": [{"parts": parts}]}
    if is_json:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    res = requests.post(url, json=body).json()
    if "candidates" not in res:
        print("Error Gemini:", res)
        exit(1)
    return res["candidates"][0]["content"]["parts"][0]["text"]

updates = tg_api("getUpdates")
if not updates.get("result"):
    print("Tidak ada pesan baru.")
    exit(0)

last_update_id = updates["result"][-1]["update_id"]
tg_api("getUpdates", {"offset": last_update_id + 1})

gaya_tersimpan = ""
if os.path.exists(GAYA_FILE):
    with open(GAYA_FILE, "r", encoding="utf-8") as f:
        gaya_tersimpan = f.read().strip()

kumpulan_media = []
instruksi_ajar = None
perintah_buku = None
chat_id_aktif = None

for item in updates["result"]:
    msg = item.get("message", {})
    cid = msg.get("chat", {}).get("id")
    teks = (msg.get("text", "") or msg.get("caption", "")).strip()
    fotos = msg.get("photo", [])
    dokumen = msg.get("document", {})

    if fotos:
        chat_id_aktif = cid
        b64 = download_tg_file(fotos[-1]["file_id"])
        kumpulan_media.append({"mime_type": "image/jpeg", "data": b64})

    if dokumen and dokumen.get("mime_type") == "application/pdf":
        chat_id_aktif = cid
        b64 = download_tg_file(dokumen["file_id"])
        kumpulan_media.append({"mime_type": "application/pdf", "data": b64})

    if teks.startswith("/ajar"):
        chat_id_aktif = cid
        instruksi_ajar = teks.replace("/ajar", "").strip() or "pelajari gambar dan PDF yang saya berikan untuk referensi"
    elif teks.startswith("/buatbuku"):
        chat_id_aktif = cid
        perintah_buku = teks.replace("/buatbuku", "").strip() or "cute little bunny rainbow adventure"

if instruksi_ajar:
    parts = [{"text": f"Analisis semua dokumen PDF dan gambar referensi yang diberikan pengguna untuk buku mewarnai anak dan sampul buku. Instruksi pengguna: {instruksi_ajar}. Ekstrak pola visual dari referensi tersebut menjadi panduan prompt bahasa Inggris yang sangat detail (ketebalan garis outline hitam, gaya mata & ekspresi kawaii, proporsi kepala dan tubuh karakter, kesederhanaan detail latar belakang agar mudah diwarnai anak, serta gaya sampul berwarna). Gabungkan dengan aturan lama ini jika relevan: {gaya_tersimpan}. Hasilkan HANYA paragraf deskripsi gaya visual dan aturan penulisan (maksimal 130 kata) tanpa basa-basi."}]

    for media in kumpulan_media:
        parts.append({"inline_data": media})

    gaya_tersimpan = call_gemini(parts, is_json=False).strip()
    with open(GAYA_FILE, "w", encoding="utf-8") as f:
        f.write(gaya_tersimpan)

    tg_api("sendMessage", {
        "chat_id": chat_id_aktif,
        "text": f"🧠 Bot Selesai Mempelajari {len(kumpulan_media)} File Referensi (PDF/Gambar)!\n\nDNA Gaya Visual Tersimpan:\n{gaya_tersimpan}\n\nSekarang ketik /buatbuku [tema] untuk mulai membuat buku dengan gaya ini."
    })

if not perintah_buku:
    print("Selesai memproses / tidak ada perintah /buatbuku.")
    exit(0)

tg_api("sendMessage", {
    "chat_id": chat_id_aktif,
    "text": f"⏳ Tim 4 Agen AI mulai memproduksi buku KDP tema:\n{perintah_buku}\n\nMenggunakan DNA gaya referensi Anda. Tunggu ±2-3 menit..."
})

prompt_gemini = f"""Kamu adalah tim Pakar SEO Amazon KDP dan Penulis Buku Mewarnai Anak usia 4-8 tahun.
Patuhi DNA Gaya Visual & Aturan Wajib hasil pelatihan pengguna berikut: "{gaya_tersimpan}"
Buatkan konsep lengkap buku mewarnai anak berdasarkan tema: "{perintah_buku}".
Wajib hasilkan output HANYA berupa JSON valid tanpa markdown:
{{
  "seo": {{
    "title": "Judul buku menarik dalam bahasa Inggris (maksimal 48 karakter)",
    "subtitle": "Subjudul kaya kata kunci Amazon KDP",
    "description_html": "Deskripsi produk Amazon KDP format HTML (<b>, <p>, <ul>, <li>)",
    "backend_keywords": ["kw1", "kw2", "kw3", "kw4", "kw5", "kw6", "kw7"],
    "categories": ["Kategori KDP 1", "Kategori KDP 2"],
    "back_cover_blurb": "Sinopsis singkat 3 kalimat untuk sampul belakang"
  }},
  "character_lock": "Deskripsi fisik karakter utama dalam bahasa Inggris yang konsisten sesuai gaya referensi",
  "cover_prompt": "Deskripsi adegan sampul depan ceria dalam bahasa Inggris (tanpa teks)",
  "pages": [
    {{
      "page_number": 1,
      "story": "Cerita bahasa Inggris singkat 2 kalimat.",
      "image_prompt": "Deskripsi adegan halaman 1 dalam bahasa Inggris (tanpa teks)"
    }}
  ]
}}
Pastikan array "pages" berisi TEPAT 11 objek (page_number 1 sampai 11)."""

book = json.loads(call_gemini([{"text": prompt_gemini}], is_json=True))

os.makedirs("aset", exist_ok=True)
seed = random.randint(100000, 999999)
char_lock = book["character_lock"]
dna_style = gaya_tersimpan if gaya_tersimpan else "cute kawaii children coloring book style, thick smooth black outlines"
coloring_style = f"{dna_style}, children coloring book page, thick uniform black outlines, pure solid white background, zero shading, no gray tones, no gradients, clean vector line art"
cover_style = f"{dna_style}, children storybook cover illustration, vibrant pastel colors, soft painted meadow and sky background, character in lower two-thirds leaving clean sky space at top, no text"
def download_img(prompt, filename):
    encoded = urllib.parse.quote(prompt)
    base_img = "".join(["https://", "image.", "pollinations.ai", "/prompt/"])
    for coba in range(3):
        try:
            url = f"{base_img}{encoded}?width=1024&height=1024&seed={seed + coba}&nologo=true&model=flux"
            res = requests.get(url, timeout=60)
            if res.status_code == 200 and "image" in res.headers.get("Content-Type", ""):
                with open(filename, "wb") as f:
                    f.write(res.content)
                Image.open(filename).verify()
                time.sleep(5)
                return
        except Exception as e:
            print(f"Retry {coba+1} untuk {filename}: {e}")
        time.sleep(8)
    img = Image.new("RGB", (1024, 1024), "white")
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([60, 60, 964, 964], radius=40, outline="black", width=8)
    img.save(filename, "JPEG")

img_paths = []
for i in range(11):
    path = f"aset/col_{i}.jpg"
    download_img(f"{char_lock}, {book['pages'][i]['image_prompt']}, {coloring_style}", path)
    img_paths.append(path)

end_path = "aset/col_11.jpg"
download_img(f"{char_lock} waving goodbye happily under crescent moon and cute stars, {coloring_style}", end_path)
img_paths.append(end_path)

cover_img_path = "aset/cover.jpg"
download_img(f"{char_lock}, {book['cover_prompt']}, {cover_style}", cover_img_path)

PAGE_SIZE = 8.5 * inch
TEXT_COLOR = HexColor("#1E293B")
PASTEL_COLORS = ["#DCEEFF", "#E2F8E9", "#ECE6FF", "#FFE8EE", "#FFF6D6"]

def draw_centered_text(c, text, y_center, font_name="Helvetica-Bold", font_size=20, max_chars=32, leading=30):
    c.setFont(font_name, font_size)
    c.setFillColor(TEXT_COLOR)
    lines = textwrap.wrap(text, width=max_chars)
    y = y_center + (((len(lines) - 1) * leading) / 2)
    for line in lines:
        c.drawCentredString(PAGE_SIZE / 2, y, line)
        y -= leading

def draw_pastel_bg(c, color_hex):
    c.setFillColor(HexColor(color_hex))
    c.rect(0, 0, PAGE_SIZE, PAGE_SIZE, stroke=0, fill=1)

interior_pdf = "Interior_24_Halaman.pdf"
c = canvas.Canvas(interior_pdf, pagesize=(PAGE_SIZE, PAGE_SIZE))

draw_pastel_bg(c, "#DCEEFF")
draw_centered_text(c, book['seo']['title'], 5.0 * inch, "Helvetica-Bold", 30, 22, 38)
draw_centered_text(c, book['seo']['subtitle'], 3.5 * inch, "Helvetica", 18, 34, 24)
c.showPage()

draw_centered_text(c, "This book belongs to:", 5.0 * inch, "Helvetica-Bold", 20, 30, 26)
c.setStrokeColor(TEXT_COLOR)
c.setLineWidth(2)
c.line(1.8 * inch, 4.1 * inch, 6.7 * inch, 4.1 * inch)
c.showPage()

c.drawImage(img_paths[0], 0.65*inch, 0.65*inch, width=7.2*inch, height=7.2*inch, preserveAspectRatio=True)
c.showPage()

for i in range(10):
    draw_pastel_bg(c, PASTEL_COLORS[i % len(PASTEL_COLORS)])
    draw_centered_text(c, book['pages'][i]['story'], 4.25 * inch, "Helvetica-Bold", 21, 30, 32)
    c.showPage()
    c.drawImage(img_paths[i+1], 0.65*inch, 0.65*inch, width=7.2*inch, height=7.2*inch, preserveAspectRatio=True)
    c.showPage()

draw_pastel_bg(c, "#DCEEFF")
draw_centered_text(c, book['pages'][10]['story'] + " The End.", 4.25 * inch, "Helvetica-Bold", 21, 30, 32)
c.showPage()
c.save()

COVER_W, COVER_H = 17.31 * inch, 8.75 * inch
cover_pdf = "Cover_Depan_Belakang.pdf"
cc = canvas.Canvas(cover_pdf, pagesize=(COVER_W, COVER_H))

front_x = 8.685 * inch
front_center_x = front_x + (4.25 * inch)
cc.drawImage(cover_img_path, front_x, 0, width=8.625*inch, height=8.75*inch)

cc.setFillColor(white)
cc.roundRect(front_x + 0.85*inch, 6.45*inch, 6.8*inch, 1.75*inch, 22, stroke=0, fill=1)
cc.setFillColor(TEXT_COLOR)
cc.setFont("Helvetica-Bold", 25)
ty = 7.65 * inch
for line in textwrap.wrap(book['seo']['title'], width=22)[:2]:
    cc.drawCentredString(front_center_x, ty, line)
    ty -= 30
cc.setFont("Helvetica-Bold", 14)
cc.drawCentredString(front_center_x, 6.7 * inch, book['seo']['subtitle'][:52])

cc.setFillColor(HexColor("#DCEEFF"))
cc.rect(0, 0, 8.625*inch, COVER_H, stroke=0, fill=1)
back_center_x = 4.375 * inch
cc.setFillColor(TEXT_COLOR)
cc.setFont("Helvetica-Bold", 20)
cc.drawCentredString(back_center_x, 7.1 * inch, "About This Book")
cc.setFont("Helvetica", 14)
by = 6.5 * inch
for line in textwrap.wrap(book['seo']['back_cover_blurb'], width=46)[:8]:
    cc.drawCentredString(back_center_x, by, line)
    by -= 22

cc.setFillColor(white)
cc.roundRect(1.3*inch, 1.3*inch, 2.7*inch, 2.7*inch, 15, stroke=0, fill=1)
cc.roundRect(4.7*inch, 1.3*inch, 2.7*inch, 2.7*inch, 15, stroke=0, fill=1)
cc.drawImage(img_paths[0], 1.45*inch, 1.45*inch, width=2.4*inch, height=2.4*inch)
cc.drawImage(img_paths[5], 4.85*inch, 1.45*inch, width=2.4*inch, height=2.4*inch)
cc.save()

seo = book["seo"]
pesan_seo = f"✅ BUKU KDP SELESAI!\n\n📌 Title: {seo['title']}\n📌 Subtitle: {seo['subtitle']}\n\n🔑 7 Backend Keywords:\n{', '.join(seo['backend_keywords'])}\n\n📂 Categories:\n{' | '.join(seo['categories'])}\n\n📝 HTML Description:\n{seo['description_html']}"

tg_api("sendMessage", {"chat_id": chat_id_aktif, "text": pesan_seo})
with open(interior_pdf, "rb") as f1:
    tg_api("sendDocument", {"chat_id": chat_id_aktif, "caption": "📖 Interior 24 Halaman (8.5 x 8.5 inci)"}, {"document": f1})
with open(cover_pdf, "rb") as f2:
    tg_api("sendDocument", {"chat_id": chat_id_aktif, "caption": "🎨 Cover Depan & Belakang (Siap Upload KDP)"}, {"document": f2})
