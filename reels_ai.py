# Uzun YouTube videomizning ovozidan Shorts/Reels uchun eng qiziqarli bo'laklarni tanlash (Gemini).
# Kirish: reels/<nom>.m4a (videoning ovozi). Chiqish: reels/<nom>.json — vaqtli matn va tanlangan bo'laklar.
import glob, json, os, re, sys, time, urllib.request

KEY = os.environ["GEMINI_KEY"]
MODELS = [m for m in os.environ.get("MODELS", "gemini-3.8-flash gemini-3.6-flash").split()]
BASE = "https://generativelanguage.googleapis.com"

PROMPT = """Bu — "InterFutbol TV" YouTube kanalining o'zbek tilidagi videosining ovozi (diktor — kanal egasi).
Vazifa: shu videodan YouTube Shorts va Instagram Reels uchun ENG QIZIQARLI 5 ta mustaqil bo'lakni tanla.

DUR
Talablar har bir bo'lakka:
- uzunligi 30–58 soniya (QAT'IY: 58 soniyadan oshmasin);
- o'zi alohida tushunarli: boshida kontekst bor (kim haqida), oxiri tugallangan gap bilan tugaydi — gap o'rtasida kesilmaydi;
- eng kuchli faktlar: hayratlanarli xarid, katta raqam, kutilmagan voqea, kulgili holat;
- bo'laklar bir-birini takrorlamaydi va ustma-ust tushmaydi.

Javob FAQAT JSON (boshqa matn yo'q), shu tuzilishda:
{
  "transcript": [{"s": 0.0, "e": 7.4, "t": "gap matni"}, ...],   // butun video, har bir gap aniq boshlanish/tugash soniyasi bilan
  "clips": [
    {"start": 123.4, "end": 170.2, "title": "Shorts uchun qisqa sarlavha (60 belgigacha)",
     "hook": "birinchi 2 soniyada ekranda chiqadigan qisqa ilmoq (5–7 so'z)",
     "why": "nega qiziqarli (1 gap)", "people": ["Neymar"], "score": 9}
  ]
}
Vaqtlar soniyada, o'nlik kasr bilan, ovozga aniq mos. start — gap boshlanishidan 0.2 s oldin, end — gap tugaganidan 0.3 s keyin.
Matn o'zbek lotin yozuvida (o', g', sh, ch bilan), futbolchi va klub nomlari asl rasmiy yozuvda (Neymar, Lamine Yamal, Mario Balotelli)."""


def http_json(url, data=None, headers=None, method=None, timeout=300):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r), r.headers


def upload(path, mime):
    size = os.path.getsize(path)
    req = urllib.request.Request(f"{BASE}/upload/v1beta/files?key={KEY}", data=json.dumps({"file": {"display_name": os.path.basename(path)}}).encode(),
                                 headers={"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                                          "X-Goog-Upload-Header-Content-Length": str(size), "X-Goog-Upload-Header-Content-Type": mime,
                                          "content-type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        up = r.headers.get("X-Goog-Upload-URL")
    with open(path, "rb") as f:
        info, _ = http_json(up, data=f.read(), headers={"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize",
                                                         "content-length": str(size)}, method="POST")
    file = info["file"]
    for _ in range(100):
        if file.get("state") == "ACTIVE":
            return file
        time.sleep(3)
        file, _ = http_json(f"{BASE}/v1beta/{file['name']}?key={KEY}")
    raise SystemExit("fayl faollashmadi")


def ask(file, mime):
    fd = {"file_uri": file["uri"]}
    if mime:
        fd["mime_type"] = mime
    gc = {"temperature": 0.3, "maxOutputTokens": 65000, "responseMimeType": "application/json"}
    if not mime:
        gc["mediaResolution"] = "MEDIA_RESOLUTION_LOW"
    body = {"contents": [{"parts": [{"text": PROMPT}, {"file_data": fd}]}], "generationConfig": gc}
    for model in MODELS:
        for attempt in range(6):
            try:
                j, _ = http_json(f"{BASE}/v1beta/models/{model}:generateContent?key={KEY}", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"}, method="POST", timeout=600)
                text = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]).strip()
                text = re.sub(r"^```(?:json)?|```$", "", text).strip()
                d = json.loads(text)
                if d.get("clips"):
                    d["model"] = model
                    return d
                print("bo'sh javob", model)
            except Exception as e:
                print("gemini", model, attempt + 1, str(e)[:300])
                time.sleep(20 + attempt * 15)
    raise SystemExit("Gemini javob bermadi")


jobs = [(p, p[:-4] + ".json") for p in sorted(glob.glob("reels/*.m4a"))]
for line in open("reels/yt.txt").read().split() if os.path.exists("reels/yt.txt") else []:
    jobs.append((line, "reels/" + line.split("v=")[-1].split("/")[-1] + ".json"))
for path, out in jobs:
    if os.path.exists(out):
        continue
    if path.startswith("http"):
        f, mime = {"uri": path}, ""
    else:
        f, mime = upload(path, "audio/mp4"), "audio/mp4"
    dur = os.environ.get("DUR", "")
    global PROMPT
    PROMPT = PROMPT.replace("DUR", f"Videoning umumiy uzunligi {dur} soniya — barcha vaqtlar 0 dan {dur} gacha bo'lishi SHART." if dur else "")
    d = ask(f, mime)
    if dur:
        bad = [c for c in d["clips"] if c["end"] > float(dur) or c["end"] - c["start"] > 62]
        if bad:
            print("OGOHLANTIRISH: vaqti noto'g'ri bo'laklar:", len(bad))
    json.dump(d, open(out, "w"), ensure_ascii=False, indent=1)
    print("TAYYOR", out, d.get("model"), len(d.get("transcript", [])), "gap,", len(d["clips"]), "bo'lak")
    for c in d["clips"]:
        print(f'  {c["start"]:.1f}-{c["end"]:.1f} ({c["end"]-c["start"]:.0f}s) [{c.get("score")}] {c["title"]} | {c.get("hook")}')
