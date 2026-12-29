# INTER DIKTOR — KAYFIYAT BO'YICHA OHANG NAMUNALARI (2026-12-29, Bratan: "kayfiyatli joyda kayfiyat bilan, xafa mavzuda xafaroq, agressiv joyda agressiv,
# huddi odam o'qigandek jonli bo'lsin"). F5 diktor intonatsiyani ohang namunasidan oladi. Shuning uchun bazadagi TOZA bo'laklar (dkbasecheck:
# o'xshashlik >= 0.97, ortiqcha/tushgan so'z yo'q, 7–13 soniya) ichidan har kayfiyat uchun bittadan namuna tanlanadi — ham matn mazmuni, ham ovozning
# o'zi (balandlik o'zgaruvchanligi, kuch, tezlik) bo'yicha — va botga ttsref:<ovoz>_<kayfiyat> bo'lib saqlanadi. kg/say.py har abzatsning kayfiyatini
# aniqlab, shu namuna bilan o'qiydi.
import csv, hashlib, io, os, re, urllib.parse, urllib.request, zipfile
import numpy as np, requests, soundfile as sf
from huggingface_hub import HfApi, hf_hub_download

W = "https://inter-futbol-bot.gcw808.workers.dev"
H = {"x-key": hashlib.sha256(("ub-" + os.environ["BOT_TOKEN"]).encode()).hexdigest()[:40], "user-agent": "dkmoodref"}
VOICE = os.environ.get("VOICE") or "kozim_komilov"
tok = os.environ["HF_TOKEN"]
MOOD_RE = {
    "hayajon": r"!|ajoyib|g'alaba|chempion|rekord|tarixiy|sensatsiya|zo'r|hayratlan|g'olib|sovrin|kubok",
    "xafa": r"vafot|fojia|jarohat|afsus|mag'lub|yig'la|qayg'u|ayrildi|kasal|tugadi|umidsizlik|og'ir",
    "agressiv": r"nokaut|janjal|mojaro|urdi|zarba|kaltak|adovat|g'azab|tahdid|qasos|provokatsiya|bosim|jang",
}

rows = []
for i in range(6):
    u = f"https://raw.githubusercontent.com/gcw808-svg/interfutbol-video/diktor-natija/natija/baza_{i}.csv"
    rows += list(csv.reader(urllib.request.urlopen(u, timeout=60).read().decode("utf-8").splitlines(), delimiter="|"))[1:]
good = [r for r in rows if float(r[3]) >= 0.97 and int(r[4]) == 0 and int(r[5]) == 0 and 7 <= float(r[2]) <= 13 and not re.search(r"\?", r[8])]
print("toza nomzodlar:", len(good), flush=True)

api = HfApi(token=tok)
repo = api.whoami()["name"] + "/inter-diktor"
import librosa

feats, zcache = [], {}
for r in good:
    if r[0] not in zcache:
        zcache[r[0]] = zipfile.ZipFile(hf_hub_download(repo, f"data/{VOICE}/{r[0]}.zip", token=tok))
    b = zcache[r[0]].read(r[1])
    y, sr = sf.read(io.BytesIO(b), dtype="float32", always_2d=True)
    y = y.mean(1)
    y16 = librosa.resample(y, orig_sr=sr, target_sr=16000)
    f0, vf, _ = librosa.pyin(y16, fmin=70, fmax=350, sr=16000, frame_length=1024)
    f0 = f0[~np.isnan(f0)]
    if len(f0) < 20:
        continue
    rms = librosa.feature.rms(y=y16)[0]
    rate = len(re.sub(r"[^a-z]", "", r[8].lower())) / float(r[2])
    feats.append({"r": r, "b": b, "pmean": float(np.median(f0)), "pstd": float(np.std(np.log(f0))), "rms": float(np.mean(rms)), "rate": rate})
print("o'lchangan:", len(feats), flush=True)
z = lambda k: (lambda a: (a - a.mean()) / (a.std() + 1e-9))(np.array([x[k] for x in feats]))
P, S, E, R = z("pmean"), z("pstd"), z("rms"), z("rate")
score = {
    "oddiy": -(np.abs(P) + np.abs(S) + np.abs(E) + np.abs(R)),          # o'rtacha, tekis, tabiiy hikoya
    "hayajon": 1.2 * S + 0.8 * P + 0.6 * E + 0.3 * R,                     # ohang ko'p o'zgaradi, baland, kuchli
    "xafa": -0.9 * P - 0.7 * E - 0.6 * R - 0.4 * S,                       # past, sokin, sekin
    "agressiv": 1.1 * E + 0.7 * R + 0.4 * P,                               # kuchli, tez, qat'iy
}
for mood, sc in score.items():
    sc = sc.copy()
    if mood in MOOD_RE:
        sc += np.array([1.0 if re.search(MOOD_RE[mood], x["r"][8], re.I) else 0.0 for x in feats])
    best = feats[int(np.argmax(sc))]
    t = re.sub(r"\s+", " ", best["r"][8].replace("ʻ", "'").replace("‘", "'").replace("’", "'")).strip()
    key = f"{VOICE}_{mood}"[:30]
    rr = requests.post(W + "/ub/ttsref?m=" + key + "&t=" + urllib.parse.quote(t), data=best["b"], headers=H, timeout=120)
    print(f"{mood}: {best['r'][0]}/{best['r'][1]} {best['r'][2]}s balandlik {best['pmean']:.0f}Hz o'zgaruvchanlik {best['pstd']:.3f} kuch {best['rms']:.3f} tezlik {best['rate']:.1f} → {rr.text[:40]} | {t[:120]}", flush=True)
