# INTER DIKTOR — WORD FAYLDAN AUDIO (2026-11-19, Bahtiyor aka: "Kozim Komilovni tanlab Word fayl tashlasam, ichidagi mavzu va abzatslarga qarab audio tayyorlasin").
# Kaggle'ning bepul videokartasida ishlaydi (videokartasiz serverda bir Word soatlab o'qilardi). Word mavzularga (sarlavhalarga) bo'linadi:
# har mavzu — alohida audio fayl, abzatslar orasida pauza. Sarlavha va yorliq qatorlari ("Mavzu:", "YouTube uchun sarlavha:") o'qilmaydi.
# Har bo'lak o'qilgach o'zbekcha eshitish modeli bilan tekshiriladi; mos kelmasa qayta o'qiladi va eng yaxshisi olinadi.
# Matn va sarlavhalar jurnalga chiqarilmaydi (faqat sonlar). K — vaqtinchalik kalit.
import difflib, json, os, re, subprocess, sys, time, traceback, urllib.parse, urllib.request

K = "__K__"
HF = "__HF__"
TID = "__REF__"
W = "https://inter-futbol-bot.gcw808.workers.dev"
RAW = "https://raw.githubusercontent.com/gcw808-svg/interfutbol-video/main/"
LABELS = r"^(mavzu|youtube|sarlavha|tavsif|teg|heshteg|hashtag|davomiylig|format|manba|izoh|eslatma|kalit|thumbnail|muqova|video|ssenariy|reja|til|ovoz|uslub|maqsad)[^.!?:]{0,40}:\s"


def get(path, binary=False):
    rq = urllib.request.Request(W + path, headers={"user-agent": "kgsay"})
    b = urllib.request.urlopen(rq, timeout=180).read()
    return b if binary else json.loads(b or b"{}")


def post(path, data, hdr=None):
    rq = urllib.request.Request(W + path, data=data, method="POST", headers={"user-agent": "kgsay", **(hdr or {})})
    return urllib.request.urlopen(rq, timeout=300).read().decode()


def say(chat, t):
    try:
        post("/dkx/say?k=" + K, json.dumps({"to": chat, "text": t}).encode(), {"content-type": "application/json"})
    except Exception as e:
        print("say xato", type(e).__name__, flush=True)


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": "0"})
    if r.returncode:
        print((r.stderr or "")[-800:].replace(HF, "[HF]"), flush=True)
        raise Exception("buyruq xatosi: " + c[:50])


def sections(path):
    # [(sarlavha, [abzats, ...]), ...] — sarlavha: Word uslubi "Heading/Title" yoki qisqa (≤8 so'z), oxirida tinish belgisi yo'q qator
    if path.lower().endswith(".txt"):
        lines = [(x, "") for x in open(path, encoding="utf-8", errors="ignore").read().split("\n")]
    else:
        import docx
        d = docx.Document(path)
        def ptext(el0):
            o = []
            for el in el0.iter():
                tg = el.tag.rsplit("}", 1)[-1]
                if tg == "t":
                    o.append(el.text or "")
                elif tg in ("br", "cr", "pict"):
                    o.append("\n")
                elif tg == "tab":
                    o.append(" ")
            return "".join(o)
        lines = []
        for p in d.paragraphs:
            stn = (p.style.name if p.style is not None else "") or ""
            lines += [(ln, stn) for ln in ptext(p._p).split("\n")]
        # 2026-11-27: matn jadval, ramka yoki matn maydoni ichida bo'lsa oddiy xatboshilardan hech narsa chiqmaydi — unda hujjatdagi HAMMA xatboshilar olinadi
        def usable(ls):
            return sum(1 for t, st in ls if len((t or "").split()) > 8)
        if usable(lines) < 3:
            allp = []
            for el in d.element.body.iter():
                if el.tag.rsplit("}", 1)[-1] == "p":
                    allp += [(ln, "") for ln in ptext(el).split("\n")]
            print(f"Word: oddiy xatboshilarda matn yo'q ({len(lines)} qator) — butun hujjatdan olindi ({len(allp)} qator)", flush=True)
            if usable(allp) > usable(lines):
                lines = allp
    # 2026-12-19 (Bahtiyor aka, "15 gigant klub" Word fayli): diktor matnidan keyin montaj ko'rsatmalari, oblojka va h.k. bor edi va ular ham o'qildi;
    # ssenariy oxiri keyingi matnga yopishib qolgan ("ko'rishguncha!YouTube ..."), boshida "Mavzu: SARLAVHA" birinchi gapga yopishgan.
    # Endi: yopishgan gaplar ajratiladi, "Mavzu:" sarlavhasi o'qilmaydi, ssenariydan tashqari bo'lim boshlangan joyda o'qish TO'XTAYDI.
    STOP = re.compile(r"(oblojka|thumbnail|montaj\s*prompt|work\s+uchun|loyiha\s+mavzusi|manba\s+materiallari|vizual\s+konsepsiya|yakuniy\s+nazorat|post-production|montajchi|✅)", re.I)
    sp = []
    for t, stn in lines:
        t = re.sub(r"([.!?…])(?=[A-ZА-ЯЎҚҒҲ])", r"\1\n", t or "")
        m = re.match(r"\s*(?i:mavzu)\s*:\s*((?:[A-ZА-ЯЎҚҒҲ0-9‘’ʻʼ'`\-]+\s+){2,}?)(?=[A-ZА-ЯЎҚҒҲ][a-zа-яўқғҳ‘’ʻʼ'`])", t)
        if m and m.group(1).strip().upper() == m.group(1).strip():
            sp.append((m.group(1).strip(), "Heading 1")); t = t[m.end():]
        elif re.match(r"\s*mavzu\s*:", t, re.I):
            sp.append((re.sub(r"(?i)^\s*mavzu\s*:\s*", "", t).strip(), "Heading 1")); continue
        sp += [(x, stn) for x in t.split("\n")]
    lines = []
    for t, stn in sp:
        if STOP.search(t or ""):
            print("ssenariy shu yerda tugadi deb olindi (keyingi qismlar o'qilmaydi)", flush=True)
            break
        lines.append((t, stn))
    out, cur = [], ["", []]
    for t, stn in lines:
        t = re.sub(r"[\(\[\{][^\)\]\}]*o['‘’ʻʼ`]?qima[^\)\]\}]*[\)\]\}]", " ", t or "", flags=re.I)
        t = re.sub(r"\s+", " ", t).strip()
        if not t or re.match(r"o['‘’ʻʼ`]?qima\b", t, re.I):
            continue
        if re.match(LABELS, t, re.I):
            continue
        head = bool(re.match(r"(heading|title|subtitle|sarlavha|заголов)", stn, re.I)) or (len(t.split()) <= 8 and not re.search(r"[.!?…:;,»”\"]$", t))
        if head:
            if cur[1]:
                out.append(tuple(cur))
            cur = [t, []]
        else:
            cur[1].append(t)
    if cur[1]:
        out.append(tuple(cur))
    return out


def main():
    os.chdir("/kaggle/working")
    job = get("/dkx/tjob?k=" + K + "&id=" + TID)
    if not job.get("f"):
        print("ish topilmadi", flush=True)
        return
    chat = job["chat"]
    try:
        run(job)
    except Exception as e:
        print("XATO:", traceback.format_exc()[-1500:].replace(HF, "[HF]").replace(K, "[K]"), flush=True)
        say(chat, "⚠️ Word faylni o'qishda xato chiqdi (" + type(e).__name__ + "). Faylni qayta tashlang; takrorlansa menga ayting.")
        raise


def run(job):
    chat, voice = job["chat"], job.get("v") or "Kozim Komilov"
    name = job.get("name") or "matn.docx"
    path = "matn" + (".txt" if name.lower().endswith(".txt") else ".docx")
    open(path, "wb").write(get("/dkx/tfile?k=" + K + "&id=" + TID, True))
    sh("pip install -q f5-tts python-docx")
    for fn in ("tts.py", "uznum.py"):
        open(fn, "wb").write(urllib.request.urlopen(RAW + fn, timeout=60).read())
    os.environ.setdefault("BOT_TOKEN", "x")
    os.environ.setdefault("JOB", "say")
    sys.path.insert(0, ".")
    import numpy as np, soundfile as sf, torch
    import tts as T
    secs = sections(path)
    nchar = sum(len(p) for _, ps in secs for p in ps)
    print(f"mavzular: {len(secs)}, abzatslar: {sum(len(ps) for _, ps in secs)}, belgilar: {nchar}", flush=True)
    if not secs:
        say(chat, "⚠️ Word faylda o'qiladigan matn topilmadi.")
        return
    open("ref.wav", "wb").write(get("/dkx/ttsref?k=" + K + "&m=oddiy", True))
    reft = None
    try:  # ovozning o'z (yangi, toza yozuvdan olingan) ohang namunasi bo'lsa — o'sha
        vk = re.sub(r"[^a-z0-9]+", "_", voice.lower()).strip("_")
        b2 = get("/dkx/ttsref?k=" + K + "&m=" + vk, True)
        t2 = get("/dkx/ttsreft?k=" + K + "&m=" + vk).get("t")
        if len(b2) > 20000 and t2:
            open("ref.wav", "wb").write(b2)
            reft = t2
            print("ohang namunasi:", vk, flush=True)
    except Exception as e:
        print("namuna olinmadi:", type(e).__name__, flush=True)
    # KAYFIYAT BO'YICHA OHANG NAMUNALARI (2026-12-29, Bratan: "kayfiyatli joyda kayfiyat bilan, xafa mavzuda xafaroq, agressiv joyda agressiv"):
    # dkmoodref tanlagan namunalar bo'lsa, har abzats o'z kayfiyatiga mos namuna bilan o'qiladi (F5 intonatsiyani namunadan oladi)
    mrefs = {}
    for md in ("oddiy", "hayajon", "xafa", "agressiv"):
        try:
            vk2 = re.sub(r"[^a-z0-9]+", "_", voice.lower()).strip("_")
            b3 = get("/dkx/ttsref?k=" + K + "&m=" + (vk2 + "_" + md)[:30], True)
            t3 = get("/dkx/ttsreft?k=" + K + "&m=" + (vk2 + "_" + md)[:30]).get("t")
            if len(b3) > 20000 and t3:
                open(f"ref_{md}.wav", "wb").write(b3)
                mrefs[md] = (f"ref_{md}.wav", t3)
        except Exception:
            pass
    print("kayfiyat namunalari:", sorted(mrefs), flush=True)
    def mood_of(p):
        return T.mood_of(p, tuple(mrefs))
    try:
        lex = get("/dkx/ttslex?k=" + K) or {}
    except Exception:
        lex = {}
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi(token=HF)
    repo = api.whoami()["name"] + "/inter-diktor"
    fs = [f for f in api.list_repo_files(repo) if f.endswith("/inter_diktor.safetensors")]
    fs.sort(key=lambda f: int(re.sub(r"\D", "", f.split("/")[0]) or 0))
    ckpt = hf_hub_download(repo, fs[-1], token=HF)
    mname = fs[-1].split("/")[0]
    vocab = hf_hub_download("mrmuminov/f5-tts-uzbek", "vocab.txt")
    from f5_tts.api import F5TTS
    m = F5TTS(model="F5TTS_v1_Base", ckpt_file=ckpt, vocab_file=vocab)
    asr = None
    try:
        from transformers import pipeline
        asr = pipeline("automatic-speech-recognition", model="islomov/rubaistt_v2_medium", device=0 if torch.cuda.is_available() else -1, torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32)
    except Exception as e:
        print("eshitish modeli ochilmadi:", type(e).__name__, flush=True)
    CYR = {"а":"a","б":"b","в":"v","г":"g","д":"d","е":"e","ж":"j","з":"z","и":"i","й":"y","к":"k","л":"l","м":"m","н":"n","о":"o","п":"p","р":"r","с":"s","т":"t","у":"u","ф":"f","х":"x","ц":"s","ч":"ch","ш":"sh","ъ":"","ь":"","э":"e","ю":"yu","я":"ya","ё":"yo","ў":"o","қ":"q","ғ":"g","ҳ":"h"}
    def nk(t):
        t = "".join(CYR.get(ch, ch) for ch in t.lower())
        return re.sub(r"[^a-z0-9]+", "", re.sub(r"[‘’ʻʼ`']", "", t))
    def score(wav, sr, text):
        import librosa
        y = librosa.resample(wav, orig_sr=sr, target_sr=16000) if sr != 16000 else wav
        h = asr({"raw": y, "sampling_rate": 16000}, generate_kwargs={"language": "uz", "task": "transcribe"})["text"]
        e, hh = nk(text), nk(h)
        if not e:
            return 0.0
        r = difflib.SequenceMatcher(None, e, hh).ratio()
        # TAKROR VA ORTIQCHA NUTQ (2026-12-19: "futbofutbolchisini", "Manchester City" ikki marta, chalkash joy) — baho tushadi, bo'lak qayta o'qiladi
        def ws(t):
            t = "".join(CYR.get(ch, ch) for ch in t.lower())
            return re.sub(r"[^a-z0-9 ]+", " ", re.sub(r"[‘’ʻʼ`']", "", t)).split()
        def reps(w):
            c = sum(1 for i in range(1, len(w)) if w[i] == w[i - 1] or (len(w[i - 1]) >= 3 and w[i] != w[i - 1] and w[i].startswith(w[i - 1])))
            c += sum(1 for i in range(3, len(w)) if w[i - 1:i + 1] == w[i - 3:i - 1])
            c += sum(1 for x in w if re.match(r"([a-z]{3,})\1", x))
            c += sum(1 for i in range(1, len(w)) if len(w[i]) >= 3 and w[i] != w[i - 1] and w[i - 1].endswith(w[i]))  # "namoyish ish" — so'z oxiri takrori (2026-12-30)
            return c
        extra = max(0, reps(ws(h)) - reps(ws(text)))
        # O'ZIDAN QO'SHILGAN SO'ZLAR (2026-12-29, MMA 2026 matni: gap oxirida "Xarist", "Fii" kabi matnda yo'q so'zlar qo'shilgan):
        # eshitilgan so'zlar matn so'zlari bilan tekislanadi; matnda yo'q har ortiqcha so'z va ayniqsa gap OXIRIDAGI ortiqcha so'z bahoni tushiradi
        we, wh = ws(text), ws(h)
        sm = difflib.SequenceMatcher(None, we, wh, autojunk=False)
        ins, last = 0, 0
        for tag, a1, a2, b1, b2 in sm.get_opcodes():
            if tag == "insert" or (tag == "replace" and (b2 - b1) > (a2 - a1)):
                ins += (b2 - b1) - (0 if tag == "insert" else (a2 - a1))
            if tag == "equal":
                last = b2
        tail_extra = len(wh) - last if last else 0
        # TUSHIB QOLGAN SO'ZLAR (2026-12-30, MMA matni run7 bilan: "Besh yil kutilgan..." va "Islom Maxachev..." gaplari umuman o'qilmagan):
        # matndagi so'zlarning qanchasi eshitilgani hisoblanadi; tushib qolgan har so'z bahoni keskin tushiradi
        cov = sum(b.size for b in sm.get_matching_blocks()) / max(1, len(we))
        return max(0.0, r - 0.08 * extra - max(0.0, len(hh) / len(e) - 1.10) - 0.06 * T.long_gaps(wav, sr) - 0.05 * ins - (0.15 if tail_extra >= 1 else 0.0) - 1.5 * max(0.0, 0.92 - cov))
    if not (job.get("only") or job.get("find")):
        say(chat, f"🎙 {voice}: Word qabul qilindi — {len(secs)} ta mavzu, {nchar} belgi. O'qiyapman; har mavzu alohida audio bo'lib keladi.")
    t0, sent, low = time.time(), 0, 0
    def trim(w, sr, pad=0.03):
        a = np.abs(w); f = max(1, int(0.01 * sr)); k = len(a) // f
        if k < 3: return w
        e = a[:k * f].reshape(k, f).mean(1); thr = max(e.max() * 0.04, 1e-4); idx = np.where(e > thr)[0]
        if not len(idx): return w
        return w[max(0, idx[0] * f - int(pad * sr)):min(len(w), (idx[-1] + 1) * f + int(pad * sr))]
    whole, weak = [], []
    for si, (title, paras) in enumerate(secs, 1):
        if job.get("only") and si != int(job["only"]):
            continue
        if job.get("find") and not any(job["find"].lower() in p.lower() for p in paras):
            continue
        audio, sr = [], 24000
        for p in paras:
            md = mood_of(p) if mrefs else None
            rf, rt = mrefs[md] if md else ("ref.wav", reft or T.REFS["oddiy"])
            for c in T.chunks(T.clean(T.apply_lex(T.cyr2lat(p), lex))):
                short = len(c) < 45
                # 2026-12-29: ko'proq urinish — xato/ortiqcha so'z bilan chiqqan bo'lak boshqa urug' bilan qayta o'qiladi (Kaggle videokartasida vaqt yetadi)
                plan = [(0.8, 1000), (0.65, 1077), (0.95, 1154), (0.8, 1308), (0.9, 1385)] if short else [(0.95, 1000), (0.95, 1077), (0.9, 1154), (0.95, 1231), (0.92, 1308), (0.95, 1385), (0.9, 1462)]
                best, bs = None, -1.0
                # kayfiyat namunasi bilan yaxshi chiqmasa, oxirgi urinishlar oddiy ohang namunasi bilan qilinadi (gap tushib qolmasligi uchun)
                tries = [(spd, seed, rf, rt) for spd, seed in plan]
                if md:
                    tries = tries[:-2] + [(spd, seed, "ref.wav", reft or T.REFS["oddiy"]) for spd, seed in plan[-2:]]
                for spd, seed, rf_, rt_ in (tries if asr else tries[:1]):
                    wav, sr, _ = m.infer(ref_file=rf_, ref_text=rt_, gen_text=c if re.search(r"[.!?…]$", c) else c + ".", nfe_step=32, remove_silence=False, speed=spd, seed=seed)
                    wav = np.asarray(wav, dtype=np.float32)
                    try:
                        sc = score(wav, sr, c) if asr else 1.0
                    except Exception as e:
                        print("tekshiruv xatosi:", type(e).__name__, flush=True)
                        asr, sc = None, 1.0
                    if sc > bs:
                        best, bs = wav, sc
                    if sc >= 0.92:
                        break
                low += bs < 0.8
                if bs < 0.85:  # 2026-12-29: o'zi eshitib, shubhali chiqqan gaplarni Bratanga ro'yxat qilib beradi (Word'da chizib o'tirmasligi uchun)
                    weak.append((si, c[:150]))
                # 2026-12-19 (Bahtiyor aka: "orasidagi katta intervallar bo'lmasin"): har bo'lak boshi va oxiridagi model qo'shgan jimlik kesiladi,
                # keyin bir xil, tabiiy pauza qo'yiladi — gaplar orasi 0.25 s (asl o'qishdagi o'lchov 0.26 s), abzatslar orasi 0.4 s
                audio += [trim(best, sr), np.zeros(int(0.25 * sr), dtype=np.float32)]
            audio.append(np.zeros(int(0.15 * sr), dtype=np.float32))
        full = np.concatenate(audio)
        whole += [full, np.zeros(int(0.35 * sr), dtype=np.float32)]
        sf.write("o.wav", full, sr)
        sh("ffmpeg -loglevel error -y -i o.wav -af loudnorm=I=-16:TP=-1.5 -ac 1 -ar 44100 -b:a 160k o.mp3")
        ttl = title or os.path.splitext(name)[0]
        fn = ("namuna_" if int(chat) < 0 else "") + f"{si:02d}_" + re.sub(r"[^\w\- ]+", "", ttl)[:50].strip().replace(" ", "_") + ".mp3"
        cap = f"🎙 {voice} · {si}/{len(secs)}" + (f" · {ttl}" if title else "") + f" · model {mname}"
        r = post("/dkx/send?k=" + K + "&to=" + str(chat) + (f"&reply={job['m']}" if job.get("m") else "") + "&name=" + urllib.parse.quote(fn) + "&cap=" + urllib.parse.quote(cap[:900]), open("o.mp3", "rb").read())
        okr = '"ok":true' in r
        sent += okr
        print(f"mavzu {si}/{len(secs)}: {len(full) / sr:.0f} soniya, yuborildi {okr} ({time.time() - t0:.0f}s)", flush=True)
        if job.get("only") or job.get("find"):  # qisman sinov ham o'zim eshitib tekshirishim uchun saqlanadi (2026-12-30)
            try:
                api.upload_file(path_or_fileobj="o.mp3", path_in_repo=f"tekshiruv/{TID}.mp3", repo_id=repo, commit_message=f"tekshiruv {TID}")
                print("tekshiruv nusxasi:", f"tekshiruv/{TID}.mp3", flush=True)
            except Exception as e:
                print("tekshiruv nusxasi saqlanmadi:", type(e).__name__, flush=True)
    if whole and len(secs) > 1 and not (job.get("only") or job.get("find")):
        # TO'LIQ AUDIO (2026-12-19): mavzular alohida kelgandan keyin butun matn bitta fayl bo'lib ham yuboriladi
        sf.write("all.wav", np.concatenate(whole), 24000)
        sh("ffmpeg -loglevel error -y -i all.wav -af loudnorm=I=-16:TP=-1.5 -ac 1 -ar 44100 -b:a 128k all.mp3")
        ttl = (secs[0][0] or os.path.splitext(name)[0])
        fn = ("namuna_" if int(chat) < 0 else "") + "00_TOLIQ_" + re.sub(r"[^\w\- ]+", "", ttl)[:50].strip().replace(" ", "_") + ".mp3"
        r = post("/dkx/send?k=" + K + "&to=" + str(chat) + (f"&reply={job['m']}" if job.get("m") else "") + "&name=" + urllib.parse.quote(fn) + "&cap=" + urllib.parse.quote(f"🎙 {voice} · TO'LIQ MATN · model {mname}"), open("all.mp3", "rb").read())
        print("to'liq audio yuborildi:", '"ok":true' in r, flush=True)
        # O'ZIM ESHITIB TEKSHIRISH UCHUN (2026-12-30): to'liq audio va matn yopiq HF omborida ham saqlanadi (dkasr "hf:" bilan eshitadi)
        try:
            api.upload_file(path_or_fileobj="all.mp3", path_in_repo=f"tekshiruv/{TID}.mp3", repo_id=repo, commit_message=f"tekshiruv {TID}")
            api.upload_file(path_or_fileobj="\n\n".join(((t or "") + "\n" if t else "") + "\n".join(ps) for t, ps in secs).encode(), path_in_repo=f"tekshiruv/{TID}.txt", repo_id=repo, commit_message=f"tekshiruv {TID}")
            print("tekshiruv nusxasi:", f"tekshiruv/{TID}.mp3", flush=True)
        except Exception as e:
            print("tekshiruv nusxasi saqlanmadi:", type(e).__name__, flush=True)
    if not (job.get("only") or job.get("find")):
        say(chat, f"✅ Tayyor: {sent}/{len(secs)} ta audio, {int((time.time() - t0) / 60)} daqiqada." + (f" Tekshiruvdan past o'tgan bo'laklar: {low} ta — o'sha joylarni eshitib ko'ring." if low else ""))
        if weak:  # qaysi gaplar shubhali — o'zi eshitib topganlari (7 urinishdan keyin ham to'liq to'g'ri chiqmagan)
            say(chat, "🔎 O'zim eshitib tekshirdim — shu gaplar to'liq toza chiqmadi:\n" + "\n".join(f"• {si}-mavzu: {t}" for si, t in weak[:20]))


try:
    main()
except Exception:
    print(traceback.format_exc()[-1200:].replace(HF, "[HF]").replace(K, "[K]"), flush=True)
