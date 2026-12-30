import os, json, time, random, textwrap, urllib.parse, requests
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import white, HexColor

GEMINI_KEY = os.environ["GEMINI_API_KEY"].strip()
TG_TOKEN = os.environ["TELEGRAM_TOKEN"].strip()

def tg_api(method, data=None, files=None):
    base_tg = "".join(["https://", "api.", "telegram.org", "/bot"])
    url = f"{base_tg}{TG_TOKEN}/{method}"
    if files:
        return requests.post(url, data=data, files=files).json()
    res = requests.post(url, json=data)
    return res.json()

# 1. CEK PERINTAH TERBARU DARI TELEGRAM
updates = tg_api("getUpdates", {"offset": -1})
if not updates.get("result"):
    print("Tidak ada pesan baru.")
    exit(0)

last_update = updates["result"][-1]
update_id = last_update["update_id"]
msg = last_update.get("message", {})
chat_id = msg.get("chat", {}).get("id")
text_cmd = msg.get("text", "")

# Tandai pesan sudah dibaca agar tidak diproses ulang
tg_api("getUpdates", {"offset": update_id + 1})

if not text_cmd.startswith("/buatbuku"):
    print("Bukan perintah /buatbuku.")
    exit(0)

tema = text_cmd.replace("/buatbuku", "").strip() or "cute little bunny rainbow adventure"
tg_api("sendMessage", {
    "chat_id": chat_id,
    "text": f"⏳ Tim 4 Agen AI mulai memproduksi buku KDP tema:\n*{tema}*\n\nEstimasi selesai ±2-3 menit...",
    "parse_mode": "Markdown"
})

# 2. AGEN 1 & 2: RISET SEO KDP + NASKAH CERITA (GEMINI API)
prompt_gemini = f"""
Kamu adalah tim Pakar SEO Amazon KDP dan Penulis Buku Mewarnai Anak usia 4-8 tahun.
Buatkan konsep lengkap buku mewarnai anak berdasarkan tema: "{tema}".
Wajib hasilkan output HANYA berupa JSON valid tanpa markdown:
{{
  "seo": {{
    "title": "Judul buku menarik dalam bahasa Inggris (maksimal 48 karakter)",
    "subtitle": "Subjudul kaya kata kunci Amazon KDP (contoh: A Cute Coloring Storybook for Kids Ages 4-8)",
    "description_html": "Deskripsi produk Amazon KDP format HTML (gunakan tag <b>, <p>, <ul>, <li>) yang persuasif",
    "backend_keywords": ["kw1", "kw2", "kw3", "kw4", "kw5", "kw6", "kw7"],
    "categories": ["Kategori KDP 1", "Kategori KDP 2"],
    "back_cover_blurb": "Sinopsis singkat 3 kalimat menarik untuk sampul belakang"
  }},
  "character_lock": "Deskripsi fisik karakter utama dalam bahasa Inggris yang sangat konsisten (contoh: cute chubby baby bear wearing a buttoned raincoat and rain boots, big round sparkling eyes, simple kawaii design)",
  "cover_prompt": "Deskripsi adegan sampul depan ceria dalam bahasa Inggris (tanpa teks)",
  "pages": [
    {{
      "page_number": 1,
      "story": "Cerita bahasa Inggris singkat 2 kalimat.",
      "image_prompt": "Deskripsi adegan halaman 1 dalam bahasa Inggris (tanpa teks)"
    }}
  ]
}}
Pastikan array "pages" berisi TEPAT 11 objek (page_number 1 sampai 11).
"""

base_gem = "".join(["https://", "generativelanguage.", "googleapis.com", "/v1beta/models/gemini-2.5-flash:generateContent?key="])
gemini_url = f"{base_gem}{GEMINI_KEY}"
req_body = {
    "contents": [{"parts": [{"text": prompt_gemini}]}],
    "generationConfig": {"responseMimeType": "application/json"}
}
res_gem = requests.post(gemini_url, json=req_body).json()
book = json.loads(res_gem["candidates"][0]["content"]["parts"][0]["text"])

# 3. AGEN 3: BUAT 12 GAMBAR MEWARNAI + 1 SAMPUL KONSISTEN (POLLINATIONS.AI)
os.makedirs("aset", exist_ok=True)
seed = random.randint(100000, 999999)
char_lock = book["character_lock"]
coloring_style = "cute kawaii children coloring book illustration, thick smooth uniform black outlines, pure solid white background, zero shading, no gray tones, no gradients, simple large shapes easy for kids to color, clean vector line art"
cover_style = "cute kawaii children storybook cover illustration, vibrant pastel colors, soft painted meadow and sky background, character positioned in lower two-thirds leaving clean sky space at the top, cheerful expression, clean outlines, no text"

def download_img(prompt, filename):
    encoded = urllib.parse.quote(prompt)
    base_img = "".join(["https://", "image.", "pollinations.ai", "/prompt/"])
    url = f"{base_img}{encoded}?width=1024&height=1024&seed={seed}&nologo=true&model=flux"
    img_data = requests.get(url, timeout=60).content
    with open(filename, "wb") as f:
        f.write(img_data)
    time.sleep(3)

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

# 4. AGEN 4: RAKIT PDF 24 HALAMAN (8.5x8.5 INCI) & SAMPUL KDP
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

# Hal 1: Judul Pastel
draw_pastel_bg(c, "#DCEEFF")
draw_centered_text(c, book['seo']['title'], 5.0 * inch, "Helvetica-Bold", 30, 22, 38)
draw_centered_text(c, book['seo']['subtitle'], 3.5 * inch, "Helvetica", 18, 34, 24)
c.showPage()

# Hal 2: Kepemilikan
draw_centered_text(c, "This book belongs to:", 5.0 * inch, "Helvetica-Bold", 20, 30, 26)
c.setStrokeColor(TEXT_COLOR)
c.setLineWidth(2)
c.line(1.8 * inch, 4.1 * inch, 6.7 * inch, 4.1 * inch)
c.showPage()

# Hal 3: Gambar 1
c.drawImage(img_paths[0], 0.65*inch, 0.65*inch, width=7.2*inch, height=7.2*inch, preserveAspectRatio=True)
c.showPage()

# Hal 4 - 23: Kiri Cerita Pastel, Kanan Gambar Mewarnai
for i in range(10):
    draw_pastel_bg(c, PASTEL_COLORS[i % len(PASTEL_COLORS)])
    draw_centered_text(c, book['pages'][i]['story'], 4.25 * inch, "Helvetica-Bold", 21, 30, 32)
    c.showPage()
    c.drawImage(img_paths[i+1], 0.65*inch, 0.65*inch, width=7.2*inch, height=7.2*inch, preserveAspectRatio=True)
    c.showPage()

# Hal 24: Penutup
draw_pastel_bg(c, "#DCEEFF")
draw_centered_text(c, book['pages'][10]['story'] + " The End.", 4.25 * inch, "Helvetica-Bold", 21, 30, 32)
c.showPage()
c.save()

# Sampul Depan & Belakang KDP (17.31 x 8.75 inci)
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

# 5. KIRIM HASIL LENGKAP KE TELEGRAM
seo = book["seo"]
pesan_seo = f"""✅ *BUKU KDP SELESAI!*

📌 *Title:* {seo['title']}
📌 *Subtitle:* {seo['subtitle']}

🔑 *7 Backend Keywords:*
{', '.join(seo['backend_keywords'])}

📂 *Categories:*
{' | '.join(seo['categories'])}

📝 *HTML Description:*
`{seo['description_html']}`"""

tg_api("sendMessage", {"chat_id": chat_id, "text": pesan_seo, "parse_mode": "Markdown"})
with open(interior_pdf, "rb") as f1:
    tg_api("sendDocument", {"chat_id": chat_id, "caption": "📖 Interior 24 Halaman (8.5 x 8.5 inci)"}, {"document": f1})
with open(cover_pdf, "rb") as f2:
    tg_api("sendDocument", {"chat_id": chat_id, "caption": "🎨 Cover Depan & Belakang (Siap Upload KDP)"}, {"document": f2})
