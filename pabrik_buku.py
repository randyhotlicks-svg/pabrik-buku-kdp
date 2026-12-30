import os, json, time, random, textwrap, base64, urllib.parse, requests
from PIL import Image, ImageOps, ImageDraw
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import black, white, HexColor

GEMINI_KEY = os.environ["GEMINI_API_KEY"].strip()
TG_TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GH_REPO = os.environ.get("GITHUB_REPOSITORY", "").strip()
GAYA_FILE = "gaya_visual.txt"

def update_kantor_3d(agen_id, persen, tema, tugas):
    if not GH_TOKEN or not GH_REPO:
        return
    try:
        api_gh = "".join(["https://", "api.", "github.com", "/repos/", GH_REPO, "/contents/status_kantor.json"])
        headers = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}
        sha = None
        get_res = requests.get(api_gh, headers=headers)
        if get_res.status_code == 200:
            sha = get_res.json().get("sha")
        payload = {"agen_aktif": agen_id, "persen": persen, "tema": tema, "tugas": tugas}
        b64_content = base64.b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8")
        body = {"message": f"Update status agen {agen_id}", "content": b64_content}
        if sha:
            body["sha"] = sha
        requests.put(api_gh, headers=headers, json=body, timeout=10)
    except Exception as e:
        print("Info kantor 3D:", e, flush=True)

def tg_api(method, data=None, files=None):
    base_tg = "".join(["https://", "api.", "telegram.org", "/bot"])
    url = f"{base_tg}{TG_TOKEN}/{method}"
    if data and "parse_mode" in data:
        del data["parse_mode"]
    if files:
        res = requests.post(url, data=data, files=files).json()
    else:
        res = requests.post(url, json=data).json()
    print(f"TG {method}:", res.get("ok"), res.get("description", ""), flush=True)
    return res

def update_animasi(chat_id, msg_id, agen_id, persen, ikon_agen, nama_agen, tema, tugas):
    isi = int(persen / 10)
    bar = "▓" * isi + "░" * (10 - isi)
    teks = f"⚙️ PABRIK BUKU KDP BERJALAN\n[{bar}] {persen}%\n\n{ikon_agen} {nama_agen}\n└ {tugas}"
    tg_api("editMessageText", {"chat_id": chat_id, "message_id": msg_id, "text": teks})
    update_kantor_3d(agen_id, persen, tema, tugas)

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
        print("Error Gemini:", res, flush=True)
        exit(1)
    return res["candidates"][0]["content"]["parts"][0]["text"]

updates = tg_api("getUpdates")
if not updates.get("result"):
    print("Tidak ada pesan baru.", flush=True)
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
        perintah_buku = teks.replace("/buatbuku", "").strip() or "cute little bunny beach adventure"

if instruksi_ajar:
    parts = [{"text": f"Analisis referensi gambar/PDF untuk buku mewarnai anak. Instruksi: {instruksi_ajar}. Ekstrak HANYA gaya garis dan proporsi karakter (chibi kawaii cartoon animal, big sparkling eyes, thick bold uniform black monoline outlines, simple large objects, minimal background, no shading) TANPA menyebut warna/3D. Gabungkan dengan: {gaya_tersimpan}. Hasilkan HANYA 1 paragraf bahasa Inggris maksimal 70 kata."}]
    for media in kumpulan_media:
        parts.append({"inline_data": media})
    gaya_tersimpan = call_gemini(parts, is_json=False).strip()
    with open(GAYA_FILE, "w", encoding="utf-8") as f:
        f.write(gaya_tersimpan)
    tg_api("sendMessage", {
        "chat_id": chat_id_aktif,
        "text": f"🧠 Bot Selesai Mempelajari {len(kumpulan_media)} Referensi!\n\nDNA Gaya Garis Tersimpan:\n{gaya_tersimpan}\n\nKetik /buatbuku [tema] untuk mulai membuat buku."
    })

if not perintah_buku:
    print("Selesai memproses / tidak ada perintah /buatbuku.", flush=True)
    exit(0)

res_awal = tg_api("sendMessage", {
    "chat_id": chat_id_aktif,
    "text": f"⚙️ PABRIK BUKU KDP BERJALAN\n[▓░░░░░░░░░] 10%\n\n🧠 Agen 1 (Orion): Pakar SEO Amazon KDP\n└ Meriset kata kunci & judul untuk tema: {perintah_buku}..."
})
status_msg_id = res_awal["result"]["message_id"]
update_kantor_3d(1, 10, perintah_buku, "Orion meriset kata kunci & judul Amazon KDP...")

prompt_gemini = f"""Kamu adalah tim Pakar SEO Amazon KDP dan Penulis Buku Mewarnai Anak usia 3-7 tahun.
Buatkan konsep buku mewarnai anak berdasarkan tema: "{perintah_buku}".
Wajib hasilkan output HANYA berupa JSON valid tanpa markdown:
{{
  "seo": {{
    "title": "Judul buku menarik dalam bahasa Inggris (maksimal 45 karakter)",
    "subtitle": "Subjudul kaya kata kunci Amazon KDP",
    "description_html": "Deskripsi produk Amazon KDP format HTML (<b>, <p>, <ul>, <li>)",
    "backend_keywords": ["kw1", "kw2", "kw3", "kw4", "kw5", "kw6", "kw7"],
    "categories": ["Kategori KDP 1", "Kategori KDP 2"],
    "back_cover_blurb": "Sinopsis singkat 3 kalimat untuk sampul belakang"
  }},
  "character_lock": "Deskripsi karakter utama kawaii dalam bahasa Inggris (cute chibi cartoon animal with big cute eyes, smiling face, wearing simple cute outfit/hat, white fur/skin, NO dark colors)",
  "cover_prompt": "Deskripsi adegan sampul depan ceria dalam bahasa Inggris (2D flat vector illustration, vibrant pastel colors, no text)",
  "pages": [
    {{
      "page_number": 1,
      "story": "Cerita bahasa Inggris singkat maksimal 18 kata.",
      "image_prompt": "Deskripsi adegan visual yang 100% menggambarkan persis kalimat story di atas, dengan aksi karakter dan 2 benda besar yang disebutkan di cerita (tanpa menyebut warna, tanpa teks)"
    }}
  ]
}}
ATURAN WAJIB:
1. Array "pages" HARUS berisi TEPAT 12 objek (page_number 1 sampai 12).
2. Setiap "image_prompt" WAJIB menggambarkan adegan dan benda yang sama persis dengan kalimat "story" pada nomor halaman tersebut."""

update_animasi(chat_id_aktif, status_msg_id, 2, 25, "✍️", "Agen 2 (Nova): Penulis Cerita Anak", perintah_buku, "Nova menulis 12 adegan cerita & menyelaraskan tiap gambar...")
book = json.loads(call_gemini([{"text": prompt_gemini}], is_json=True))

os.makedirs("aset", exist_ok=True)
seed = random.randint(100000, 999999)
char_lock = book["character_lock"]
coloring_style = "toddler coloring book page, black and white line art ONLY, uncolored, thick bold black monoline outlines on pure white background, cute kawaii chibi cartoon style, large empty white spaces inside character and objects for kids to color, very simple minimal background with 2 large objects, NO gray, NO shading, NO dark fill, NO gradients"
cover_style = "cute chibi kawaii children storybook cover illustration, thick clean black outlines, vibrant flat pastel colors, cheerful sunny background, character in lower two-thirds leaving clean sky space at top, no text"
def download_img(prompt, filename, is_coloring=True):
    encoded = urllib.parse.quote(prompt)
    base_img = "".join(["https://", "image.", "pollinations.ai", "/prompt/"])
    for coba in range(3):
        try:
            url = f"{base_img}{encoded}?width=1024&height=1152&seed={seed + coba}&nologo=true&model=flux"
            res = requests.get(url, timeout=60)
            if res.status_code == 200 and "image" in res.headers.get("Content-Type", ""):
                raw_path = filename + "_raw.jpg"
                with open(raw_path, "wb") as f:
                    f.write(res.content)
                im = Image.open(raw_path).convert("RGB")
                im = im.crop((0, 0, 1024, 1024))
                if is_coloring:
                    gray = ImageOps.grayscale(im)
                    hist = gray.histogram()
                    dark_pixels = sum(hist[:100])
                    if dark_pixels > (1024 * 1024 * 0.4):
                        gray = ImageOps.invert(gray)
                    contrasted = ImageOps.autocontrast(gray, cutoff=2)
                    clean_bw = contrasted.point(lambda x: 0 if x < 115 else 255, 'L').convert("RGB")
                    draw = ImageDraw.Draw(clean_bw)
                    draw.rectangle([680, 920, 1024, 1024], fill="white")
                    clean_bw.save(filename, "JPEG", quality=95)
                else:
                    im.save(filename, "JPEG", quality=95)
                time.sleep(5)
                return
        except Exception as e:
            print(f"Retry {coba+1} untuk {filename}: {e}", flush=True)
        time.sleep(8)
    img = Image.new("RGB", (1024, 1024), "white")
    img.save(filename, "JPEG")

img_paths = []
total_hal = len(book["pages"])
for i in range(total_hal):
    persen_now = 30 + int((i / total_hal) * 55)
    if i % 3 == 0:
        update_animasi(chat_id_aktif, status_msg_id, 3, persen_now, "🎨", "Agen 3 (Aura): Art Studio", perintah_buku, f"Aura menggambar adegan cerita {i+1} dari {total_hal}...")
    path = f"aset/col_{i}.jpg"
    download_img(f"{coloring_style}, {char_lock}, {book['pages'][i]['image_prompt']}", path, is_coloring=True)
    img_paths.append(path)

update_animasi(chat_id_aktif, status_msg_id, 3, 88, "🖼️", "Agen 3 (Aura): Cover Artist", perintah_buku, "Aura melukis sampul depan penuh warna cerah...")
cover_img_path = "aset/cover.jpg"
download_img(f"{cover_style}, {char_lock}, {book['cover_prompt']}", cover_img_path, is_coloring=False)

update_animasi(chat_id_aktif, status_msg_id, 4, 95, "📐", "Agen 4 (Mika): Layout Desk", perintah_buku, "Mika menyusun pasangan cerita & gambar 24 halaman...")

PAGE_SIZE = 8.5 * inch
TEXT_COLOR = HexColor("#1E293B")

def draw_rounded_frame(c):
    c.setStrokeColor(black)
    c.setLineWidth(3.5)
    margin = 0.55 * inch
    c.roundRect(margin, margin, PAGE_SIZE - 2*margin, PAGE_SIZE - 2*margin, 28, stroke=1, fill=0)

def draw_centered_text(c, text, y_center, font_name="Helvetica-Bold", font_size=19, max_chars=34, leading=28):
    c.setFont(font_name, font_size)
    c.setFillColor(TEXT_COLOR)
    lines = textwrap.wrap(text, width=max_chars)
    y = y_center + (((len(lines) - 1) * leading) / 2)
    for line in lines:
        c.drawCentredString(PAGE_SIZE / 2, y, line)
        y -= leading

interior_pdf = "Interior_24_Halaman.pdf"
c = canvas.Canvas(interior_pdf, pagesize=(PAGE_SIZE, PAGE_SIZE))

draw_rounded_frame(c)
draw_centered_text(c, book['seo']['title'], 5.7 * inch, "Helvetica-Bold", 28, 24, 36)
draw_centered_text(c, book['seo']['subtitle'], 4.3 * inch, "Helvetica", 16, 36, 22)
draw_centered_text(c, "This book belongs to:", 2.6 * inch, "Helvetica-Bold", 16, 30, 22)
c.setStrokeColor(black)
c.setLineWidth(2)
c.line(2.2 * inch, 1.9 * inch, 6.3 * inch, 1.9 * inch)
c.showPage()

for i in range(11):
    draw_rounded_frame(c)
    draw_centered_text(c, book['pages'][i]['story'], 4.25 * inch, "Helvetica-Bold", 19, 34, 28)
    c.showPage()
    draw_rounded_frame(c)
    c.drawImage(img_paths[i], 0.85*inch, 0.85*inch, width=6.8*inch, height=6.8*inch, preserveAspectRatio=True)
    c.showPage()

draw_rounded_frame(c)
penutup_teks = book['pages'][11]['story'] if len(book['pages']) > 11 else "What a wonderful adventure!"
draw_centered_text(c, penutup_teks + "\n\nThe End.", 4.35 * inch, "Helvetica-Bold", 18, 34, 26)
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

update_animasi(chat_id_aktif, status_msg_id, 4, 100, "✅", "Semua 4 Agen Selesai!", perintah_buku, "Paket SEO & file PDF siap upload KDP telah dikirim ke Telegram!")

seo = book["seo"]
pesan_seo = f"✅ BUKU KDP SELESAI!\n\n📌 Title: {seo['title']}\n📌 Subtitle: {seo['subtitle']}\n\n🔑 7 Backend Keywords:\n{', '.join(seo['backend_keywords'])}\n\n📂 Categories:\n{' | '.join(seo['categories'])}\n\n📝 HTML Description:\n{seo['description_html']}"

tg_api("sendMessage", {"chat_id": chat_id_aktif, "text": pesan_seo})
with open(interior_pdf, "rb") as f1:
    tg_api("sendDocument", {"chat_id": chat_id_aktif, "caption": "📖 Interior 24 Halaman (8.5 x 8.5 inci)"}, {"document": f1})
with open(cover_pdf, "rb") as f2:
    tg_api("sendDocument", {"chat_id": chat_id_aktif, "caption": "🎨 Cover Depan & Belakang (Siap Upload KDP)"}, {"document": f2})
