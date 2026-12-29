# Inter Futbol diktor: botdan kelgan matnni Bahtiyor aka ovozida o'qish (F5-TTS, o'zbekcha model, videokartasiz)
import hashlib, io, json, os, re, subprocess, sys, time
import numpy as np, requests, soundfile as sf, torch
import torchaudio
from uznum import norm

BOT = os.environ["BOT_TOKEN"]; JOB = os.environ["JOB"]; MOOD = os.environ.get("MOOD", "oddiy")
W = "https://inter-futbol-bot.gcw808.workers.dev"
KEY = hashlib.sha256(("ub-" + BOT).encode()).hexdigest()[:40]
H = {"x-key": KEY, "user-agent": "InterFutbolTTS"}
API = f"https://api.telegram.org/bot{BOT}/"
REFS = {
    "oddiy": "Eng muhimi, g'olib futbolchi mukofotni o'zida saqlab qoladi. Bu esa Oltin to'pni sportdagi eng shaxsiy va qadrli sovrinlardan biriga aylantiradi.",
    "xafa": "Tilni deyarli bilmay kelgan o'smir uchun bu katta qadam. Ammo uning oldida hali eng og'ir sinovlar turardi.",
    "hayajon": "Bugun futbol olamidagi eng noodatiy garovlar va ularning kutilmagan oqibatlari haqida gaplashamiz!",
}
torch.set_num_threads(os.cpu_count() or 2)

def _load(p, *a, **k):
    x, sr = sf.read(p, dtype="float32", always_2d=True)
    return torch.from_numpy(x.T.copy()), sr
torchaudio.load = _load  # torchcodec'siz o'qish

def say(chat, text):
    requests.post(API + "sendMessage", json={"chat_id": chat, "text": text}, timeout=30)

# harfma-harf o'qiladigan qisqartmalar — katta harfligicha qoladi (qolgan KATTA HARFLI so'zlar oddiy so'zga aylantiriladi)
ACR = {"UFC", "MMA", "BMF", "PFL", "MVP", "BAA", "AQSH", "NBA", "FIFA", "UEFA", "PSJ", "MLS", "VAR", "BMT", "AFC", "OAV", "IFC", "ONE", "WBA", "WBC", "IBF", "WBO", "NFL", "UFA", "UZB"}

def clean(t):
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[\U0001F000-\U0001FFFF☀-➿️#*_~`<>\[\]|]", " ", t)
    t = t.replace("ʻ", "'").replace("‘", "'").replace("’", "'").replace("ʼ", "'").replace("`", "'")
    # 2026-12-29 (MMA 2026 matni): sarlavha boshqa gapga yopishib qolgan ("…BOSHLANDIYilning") — orasiga nuqta qo'yiladi
    t = re.sub(r"([A-Z'ʻ]{3,})([A-Z][a-z])", r"\1. \2", t)
    t = re.sub(r"\+(?=\s|$|[.,!?])", " plyus", t)  # Paramount+ → Paramount plyus ("+" belgisi o'qilmasdi)
    # KATTA HARFLI so'zlar (BOSHLANDI → Boshlandi). 2026-12-29: qisqartmalar (UFC, MMA, BMF, PFL, BAA) va qo'shimchali
    # qisqartmalar (UFC'dagi, MMA'si) endi o'zgartirilmaydi — avval "Ufc'dagi"/"Mma'si" bo'lib, so'z sifatida noto'g'ri o'qilardi
    t = re.sub(r"(?<![\w'])[A-Z][A-Z'ʻ]*[A-Z](?![\w'])", lambda m: m.group(0) if (m.group(0) in ACR or len(m.group(0)) < 3) else m.group(0).capitalize(), t)
    t = norm(t)
    # "Ya'ni" (Bahtiyor aka, 2026-11-20): tutuq belgisi aniq eshitilishi va so'zdan keyin qisqa pauza bo'lishi kerak — keyiniga vergul qo'yiladi ("Ya'ni, Rafinya ...")
    t = re.sub(r"(?i)(?<![\w'])(ya'ni)(?![\w'])\s*[,]?", r"\1i, ", t)  # 2026-12-19: urg'u oxirgi "i"da — "ya'nii"
    t = re.sub(r"[«»“”\"]", "", t)
    return re.sub(r"\s+", " ", t).strip()

CYR = {"а":"a","б":"b","в":"v","г":"g","д":"d","ж":"j","з":"z","и":"i","й":"y","к":"k","л":"l","м":"m","н":"n","о":"o","п":"p","р":"r","с":"s","т":"t","у":"u","ф":"f","х":"x","ц":"s","ч":"ch","ш":"sh","щ":"sh","ъ":"'","ь":"","ы":"i","э":"e","ю":"yu","я":"ya","ё":"yo","ў":"o'","қ":"q","ғ":"g'","ҳ":"h"}
def cyr2lat(t):
    # o'zbek kirill yozuvini lotinga o'girish (model faqat lotin harflarini taniydi)
    out = []
    for i, ch in enumerate(t):
        lo = ch.lower()
        if lo == "е":
            prev = t[i - 1].lower() if i else " "
            r = "ye" if (not prev.isalpha() or prev in "аеёиоуэюяўъь") else "e"
        elif lo == "ц":
            prev = t[i - 1].lower() if i else " "
            r = "ts" if prev in "аеиоуэўюя" else "s"
        elif lo in CYR:
            r = CYR[lo]
        else:
            out.append(ch); continue
        if ch != lo and r:  # bosh harf
            nxt = t[i + 1] if i + 1 < len(t) else " "
            r = r.upper() if (nxt.isupper() and len(r) > 1) else r[:1].upper() + r[1:]
        out.append(r)
    return "".join(out)

# DOIMIY TALAFFUZ QOIDALARI (Bahtiyor aka aytgan; yozuvda qanday bo'lsa ham shunday o'qiladi). Botdagi lug'at (KV ttslex) bularning ustiga qo'shiladi.
LEX0 = {
    "top-": "to'p-",              # top-klublar → to'p-klublar (2026-11-20)
    "motivatsiya": "mativatsiya",  # motivatsiya → mativatsiya (2026-11-20)
    # futbolchi va klub nomlari (Bahtiyor aka, 2026-12-19, run6 namunasi bo'yicha)
    "Deklan Rays": "Deklanreys",   # Declan Rice — qo'shib, orada pauzasiz o'qiladi
    "DeklanRays": "Deklanreys",
    "Declan Rice": "Deklanreys",
    "Capology": "Kapolojiy",       # inglizcha talaffuzda
    "Dominik": "Daminik",          # Dominik Szoboszlai
    "Morgan": "Morgn",             # Morgan Rogers
    "Aston Villa": "Astn Villa",
    "United": "Yunayted",          # Manchester United
    "Yuri": "Yurii",               # Youri Tielemans — urg'u oxirgi "i"da
    "Arabiston": "Arabiiston",     # "bis" dagi "i" yutilmasin
    "Ishonasizmi": "Ishonasiizmi", # "siz" dagi "i" yutilmasin
    "Oblak": "O'blak",             # Jan Oblak
    "Nikolo Barella": "Nikolobarella",  # qo'shib, pauzasiz
    "milanlik": "miilanlik",       # milanliklarning — urg'u "i"da
    "libos": "liibos",             # libosida — "i" yutilmasin
    "Kimmix": "Kiimmiix",          # Joshua Kimmich — ikkala "i"ga urg'u
    "Kimmich": "Kiimmiix",
    "Foden": "Fodeen",             # Phil Foden — "e" yutilmasin
    "MLS": "Emeles",               # harfma-harf, orasida pauzasiz
    "assotsiatsiya": "assosatsiya", # "ассосация" talaffuzi
    "De Paul": "De-Paul",          # Rodrigo De Paul — pauzasiz, lekin qo'shilib ham ketmasin
    "biznes": "bizznes",           # "binis" bo'lib qolmasin
    "Mane esa": "Mane eesa",       # Sadio Mane — "esa"dagi "e" yutilmasin ("эса")
    "senegal": "sinegal",          # senegallik → sinegallik
    "Parij": "Parizh",             # ruscha "Париж" — "ж" bilan (2-variant)
    "PSJ": "Peeszhe",              # harflarga alohida urg'usiz
    "Misr": "miisr",               # misrlik — "i" yutilmasin, urg'u bilan
    "Rays": "Reys",                # Raysning → Reysning
    "Bukayo": "Bukayo'",           # Bukayo Saka: oxiri "o'", k yumshoq
    "Tottenham": "Tottenhem",      # Tottenhamda → Tottenhemda
}

def long_gaps(wav, sr, lim=0.7):
    # 2026-12-19 ("qiyin emas" orasida juda katta pauza): gap ichidagi 0.7 soniyadan uzun jimlik soni (boshi va oxiri hisobga olinmaydi)
    import numpy as _np
    w = _np.abs(_np.asarray(wav, dtype=_np.float32)); f = max(1, int(0.02 * sr)); n = len(w) // f
    if n < 5: return 0
    e = w[:n * f].reshape(n, f).mean(1); thr = max(e.max() * 0.04, 1e-4); loud = _np.where(e > thr)[0]
    if len(loud) < 2: return 0
    q = e[loud[0]:loud[-1] + 1] <= thr; c = run = 0
    for x in q:
        if x: run += 1
        else:
            c += run * 0.02 > lim; run = 0
    return int(c)

def apply_lex(t, lex):
    # talaffuz lug'ati: "Napoli = Napli" -> Napolining -> Naplining (qo'shimchalar saqlanadi)
    lex = {**LEX0, **(lex or {})}
    for k in sorted(lex, key=len, reverse=True):
        v = lex[k]
        # 2026-12-29: so'z boshi bo'yicha moslash oddiy so'zlarni ham buzardi ("Yuri" → "yurish", "yurib" → "yuriish", "yuriib").
        # Endi kalitdan keyin faqat so'z tugashi yoki o'zbekcha qo'shimchalar kelsa almashtiriladi (Raysning, misrlik, libosida — ishlayveradi).
        tail = "" if not k[-1:].isalpha() else r"(?=(?:" + SUF + r")*(?![\w']))"
        t = re.sub(r"(?i)(?<![\w'])" + re.escape(k) + tail, lambda m: (v[:1].upper() + v[1:]) if m.group(0)[:1].isupper() else v, t)
    return t

SUF = r"lar|lik|ning|ni|ga|ka|qa|da|ta|dan|tan|dagi|gacha|day|dek|mi|chi|cha|ham|ku|yu|u|i|si|im|ing|imiz|ingiz|ini|ida|ining|lari|niki|dir"

# KAYFIYAT (2026-12-29, Bratan: "kayfiyatli joyda kayfiyat bilan, xafa mavzuda xafaroq, agressiv joyda agressiv") — matn bo'lagining kayfiyati.
# Natija ohang namunasini tanlaydi: ttsref:<ovoz>_<kayfiyat> (dkmoodref tanlagan). Bot (dk_say) va Word (kg/say) bir xil qoidani ishlatadi.
MOODK = {
    "hayajon": r"!|ajoyib|g'alaba|chempion|rekord|tarixiy|sensatsiya|zo'r|hayratlan|g'olib|sovrin|kubok|qahramon|orzu",
    "xafa": r"vafot|fojia|jarohat|afsus|yig'la|qayg'u|ayrildi|kasal|umidsizlik|mag'lubiyatga uchra|yutqazib|tugadi",
    "agressiv": r"nokaut|janjal|mojaro|urdi|zarba|kaltak|adovat|g'azab|tahdid|qasos|provokatsiya|tanqid|keskin|to'qnash",
}

def mood_of(text, have=("oddiy", "hayajon", "xafa", "agressiv")):
    sc = {m: len(re.findall(rx, text, re.I)) for m, rx in MOODK.items()}
    m, v = max(sc.items(), key=lambda x: x[1])
    return m if v >= 1 and m in have else ("oddiy" if "oddiy" in have else None)

def extra_words(expected_words, heard_words):
    # O'ZIDAN QO'SHILGAN SO'ZLAR (2026-12-29): matnda yo'q ortiqcha so'zlar soni va gap oxirida ortiqcha so'z bormi
    import difflib
    sm = difflib.SequenceMatcher(None, expected_words, heard_words, autojunk=False)
    ins, last = 0, 0
    for tag, a1, a2, b1, b2 in sm.get_opcodes():
        if tag == "insert" or (tag == "replace" and (b2 - b1) > (a2 - a1)):
            ins += (b2 - b1) - (0 if tag == "insert" else (a2 - a1))
        if tag == "equal":
            last = b2
    return ins, (len(heard_words) - last if last else 0)

def chunks(t, mx=170):
    sents = re.split(r"(?<=[.!?…])\s+", t)
    out, cur = [], ""
    for s in sents:
        while len(s) > mx:  # juda uzun gapni vergul bo'yicha bo'lamiz
            cut = s.rfind(",", 0, mx)
            cut = cut if cut > 40 else s.rfind(" ", 0, mx)
            if cur: out.append(cur); cur = ""
            out.append(s[:cut + 1].strip()); s = s[cut + 1:].strip()
        if len(cur) + len(s) + 1 > mx and cur: out.append(cur); cur = s
        else: cur = (cur + " " + s).strip()
    if cur: out.append(cur)
    return [c for c in out if c]

def main():
    j = requests.get(W + "/ub/ttsjob", params={"id": JOB}, headers=H, timeout=30).json()
    if not j: return
    chat, text = j["chat"], j["text"]
    ref = requests.get(W + "/ub/ttsref", params={"m": MOOD}, headers=H, timeout=60)
    ref.raise_for_status()
    open("ref.wav", "wb").write(ref.content)
    t0 = time.time()
    from huggingface_hub import hf_hub_download
    from f5_tts.api import F5TTS
    ckpt, mname = None, "asosiy model"
    tok = os.environ.get("HF_TOKEN")
    if tok:  # Bahtiyor aka ovozida o'qitilgan eng so'nggi model (Hugging Face yopiq ombori)
        try:
            from huggingface_hub import HfApi
            api = HfApi(token=tok); repo = api.whoami()["name"] + "/inter-diktor"
            fs = [f for f in api.list_repo_files(repo) if f.endswith("/inter_diktor.safetensors")]
            if fs:
                fs.sort(key=lambda f: int(re.sub(r"\D", "", f.split("/")[0]) or 0))
                ckpt = hf_hub_download(repo, fs[-1], token=tok); mname = fs[-1].split("/")[0]
        except Exception as e:
            print("o'qitilgan model topilmadi:", e, flush=True)
    if not ckpt:
        ckpt = hf_hub_download("mrmuminov/f5-tts-uzbek", "model.safetensors")
    vocab = hf_hub_download("mrmuminov/f5-tts-uzbek", "vocab.txt")
    tts = F5TTS(model="F5TTS_v1_Base", ckpt_file=ckpt, vocab_file=vocab, device="cuda" if torch.cuda.is_available() else "cpu")
    try:
        lex = requests.get(W + "/ub/ttslex", headers=H, timeout=30).json() or {}
    except Exception:
        lex = {}
    parts = chunks(clean(apply_lex(cyr2lat(text), lex)))
    NFE = int(os.environ.get("DIKTOR_NFE", "16"))  # CPU'da tezlik uchun 16; GPU'da 32
    sr_out, audio = 24000, []
    gap = np.zeros(int(0.35 * 24000), dtype=np.float32)
    for i, c in enumerate(parts):
        wav, sr_out, _ = tts.infer(ref_file="ref.wav", ref_text=REFS[MOOD], gen_text=c, nfe_step=NFE, remove_silence=False, speed=0.95)
        audio += [np.asarray(wav, dtype=np.float32), gap]
        print(f"{i+1}/{len(parts)} tayyor, {time.time()-t0:.0f}s", flush=True)
    full = np.concatenate(audio)
    sf.write("diktor.wav", full, sr_out)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "diktor.wav", "-af", "loudnorm=I=-16:TP=-1.5", "-c:a", "libmp3lame", "-b:a", "128k", "diktor.mp3"], check=True)
    cap = text if len(text) <= 900 else text[:897] + "…"
    with open("diktor.mp3", "rb") as f:
        r = requests.post(API + "sendAudio", data={"chat_id": chat, "caption": cap, "title": f"Inter Futbol diktor ({mname})", "performer": "Inter Futbol"}, files={"audio": ("diktor.mp3", f, "audio/mpeg")}, timeout=120).json()
    if not r.get("ok"): say(chat, "⚠️ Audioni yuborib bo'lmadi: " + str(r.get("description")))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        try:
            j = requests.get(W + "/ub/ttsjob", params={"id": JOB}, headers=H, timeout=30).json()
            if j: say(j["chat"], "⚠️ Diktor xatosi: " + str(e)[:300])
        finally:
            raise
