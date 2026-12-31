# Gemini klon (D.I.Ibroximov) bilan matn faylini to'liq o'qitish — 2026-12-31. Matn: GREAD_FILE; klon id: gv.json.
# Sonlar uznum bilan so'zga aylanadi; sarlavhalar alohida, ajratib o'qiladi; uslub matnga qo'shilmaydi (speech_metadata).
import base64, json, os, re, subprocess, time, urllib.request, urllib.error
import uznum
G = os.environ["GEMINI_KEY"]; M = os.environ.get("GMODEL") or "gemini-3.8-flash-tts"
vid = json.load(open("gv.json"))["id"]
raw = open(os.environ["GREAD_FILE"], encoding="utf-8").read()
raw = re.sub(r"_{5,}", "\n", raw)
raw = re.sub(r"^\s*MAVZU:\s*", "", raw)
FIX = [(r"Paramount\+", "Paramount plyus"), (r"\bBMF\b", "Bi Em Ef"), (r"\bMVP\b", "Em Vi Pi"), (r"\bPFL\b", "Pi Ef El"), (r"\bBAA\b", "Birlashgan Arab Amirliklari"),
       (r"\bAQSh\b", "Amerika Qo'shma Shtatlari"), (r"\bUFC['’]?", "Yu Ef Si"), (r"\bMMA['’]?", "Em Em Ey"), (r"\bRIZIN\b", "Rizin"), (r"\bInter Em Em Ey\b", "Inter Em Em Ey"), (r"(\w)['’](ning|ni|ga|da|dan|dagi|si)\b", r"\1\2")]
def prep(t):
    t = t.replace("ʻ", "'").replace("‘", "'").replace("’", "'").replace("ʼ", "'").replace("Т", "T")
    for a, b in FIX: t = re.sub(a, b, t, flags=re.I)
    t = uznum.norm(t)
    return re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s+", " ", t)).strip()
items = []
for line in raw.split("\n"):
    line = line.strip()
    if not line: continue
    letters = [c for c in line if c.isalpha()]
    head = letters and sum(c.isupper() for c in letters) / len(letters) > 0.8
    if head:
        items.append((True, None)); continue  # KATTA HARFLI SARLAVHALAR O'QILMAYDI — faqat bo'lim chegarasi va uzunroq pauza (Bratan, 2026-12-31: "odatda katta harflar bilan yozilgan mavzular o'qilmaydi")
    items.append((head, prep(line)))
# KUNLIK LIMIT (2026-12-31: Tier 1 da kuniga 100 so'rov — 94 bo'lak bitta matnning o'zida tugatib qo'ydi): abzatslar ~1400 belgigacha birlashtiriladi,
# sarlavha alohida qoladi; tayyor bo'laklar parts/ da saqlanadi (keyingi urinishda qayta so'ralmaydi)
grp = []
brk = True
for h, t in items:
    if h: brk = True; continue
    # bo'lak 600 belgidan oshmaydi (uzun bo'lakda ovoz "suzib" ketadi), bo'lim chegarasidan o'tmaydi; bo'lim boshi uzunroq pauza bilan
    if brk or len(grp[-1][1]) + len(t) > 600: grp.append([brk and bool(grp), t]); brk = False
    else: grp[-1][1] += " " + t
items = [tuple(x) for x in grp]
print("bo'laklar:", len(items), "sarlavhalar:", sum(h for h, _ in items))
def say(text, style):
    body = {"model": M, "input": [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": style}]}]}],
            "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": vid}]}}
    # 2026-12-31: avval FLEX (yarim narx, navbatli) — 3 urinish; band bo'lsa (503/429) oddiy darajaga qaytadi
    for k in range(7):
        body.pop("service_tier", None)
        if k < 3 and os.environ.get("GTIER", "flex") == "flex": body["service_tier"] = "flex"
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions", data=json.dumps(body).encode(), headers={"x-goog-api-key": G, "content-type": "application/json"}), timeout=900).read())
            for st in r.get("steps", []):
                for c in st.get("content", []) or []:
                    if c.get("type") == "audio": return base64.b64decode(c["data"])
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, e.read().decode()[:200]); time.sleep(10 * (k + 1))
        except Exception as e:
            print("xato", type(e).__name__); time.sleep(10)
    raise SystemExit("audio chiqmadi")
os.makedirs("parts", exist_ok=True); lst = []
# 2026-12-31: "unhurried" — asl D.I.Ibroximov o'qishiga yaqinroq sur'at (9-may sinovida klon2 97%, klon1 94%)
NARR = "Uzbek documentary sports narrator: warm, confident, unhurried; natural pauses between sentences like a real human presenter; clear pronunciation"
# 2026-12-31: uzun talaffuz ko'rsatmasi + uzun bo'laklar (1100–1400 belgi) sifatni 50–55% dan 20–25% ga tushirdi (Bratan bahosi) — qisqa uslub qaytarildi
HEAD = "Uzbek sports TV presenter announcing a new chapter title: slow, emphatic, dramatic"
for i, (h, t) in enumerate(items):
    import hashlib
    fn = "parts/" + hashlib.md5((vid + M + t + ("H" if h else "N")).encode()).hexdigest()[:16] + ".wav"
    if not os.path.exists(fn + ".bin"):
        open(fn + ".bin", "wb").write(say(t, NARR))
    subprocess.run(f"ffmpeg -loglevel error -y -i {fn}.bin -ac 1 -ar 24000 {fn}", shell=True, check=True)
    if h: lst.append("sil_long.wav")
    lst.append(fn); lst.append("sil.wav")
    print(f"{i + 1}/{len(items)}", flush=True)
subprocess.run("ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=24000:cl=mono -t 0.45 sil.wav && ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=24000:cl=mono -t 0.9 sil_long.wav", shell=True, check=True)
open("list.txt", "w").write("".join(f"file '{x}'\n" for x in lst))
subprocess.run("ffmpeg -loglevel error -y -f concat -safe 0 -i list.txt -af loudnorm=I=-16:TP=-1.5 -ac 1 -ar 44100 -b:a 128k gread.mp3", shell=True, check=True)
print("tayyor:", os.path.getsize("gread.mp3") // 1024, "KB")
