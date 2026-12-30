# D.I.Ibroximovning o'z jonli o'qishidan yangi Gemini klon (klon2) va asl o'qish bilan solishtirish — 2026-12-31.
# Yozuvlar ochiq omborga YUKLANMAYDI: ular botga shaxsiy yuborilgan (dkPriv) va shu yerdan olinadi.
import base64, json, os, subprocess, time, urllib.request, urllib.error, urllib.parse, hashlib
import numpy as np, librosa
import uznum
G = os.environ["GEMINI_KEY"]; M = os.environ.get("GM", "gemini-3.8-flash-lite-tts"); W = "https://inter-futbol-bot.gcw808.workers.dev"
key = hashlib.sha256(("ub-" + os.environ["BOT_TOKEN"]).encode()).hexdigest()[:40]
k = json.loads(urllib.request.urlopen(urllib.request.Request(W + "/ub/dkkey", data=b"{}", headers={"x-key": key, "content-type": "application/json", "user-agent": "gcmp"}), timeout=60).read())["k"]
def sh(c): subprocess.run(c, shell=True, check=True)
def gapi(path, body):
    for t in range(6):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/" + path, data=json.dumps(body).encode(), headers={"x-goog-api-key": G, "content-type": "application/json"}), timeout=240).read())
        except urllib.error.HTTPError as e:
            m = e.read().decode()[:300]; print("HTTP", e.code, m)
            if e.code != 429: raise SystemExit(1)
            time.sleep(25)
    raise SystemExit("limit")
L = json.loads(urllib.request.urlopen(urllib.request.Request(f"{W}/dkx/plist?k={k}", headers={"user-agent": "gcmp"}), timeout=60).read())
print("botdagi yozuvlar (eng yangisi birinchi):", [(x["i"], x["d"]) for x in L[:10]])
def get(i, name):
    b = urllib.request.urlopen(urllib.request.Request(f"{W}/dkx/pfile?k={k}&i={i}", headers={"user-agent": "gcmp"}), timeout=60).read()
    open(name + ".bin", "wb").write(b); sh(f"ffmpeg -loglevel error -y -i {name}.bin -ac 1 -ar 24000 -sample_fmt s16 {name}.wav"); return name + ".wav"
asl = list(reversed(L[:5]))  # yuborilish tartibida: 1-abzats ... 5-abzats
cons_i = next(x["i"] for x in L if 9 <= x["d"] <= 12 and x not in L[:5])
files = [get(x["i"], f"p{n + 1}") for n, x in enumerate(asl)]
get(cons_i, "cons")
# namuna: 2- va 3-abzats (jami ~29 s, Google chegarasi 30 s)
sh("ffmpeg -loglevel error -y -i p2.wav -i p3.wav -filter_complex '[0:a][1:a]concat=n=2:v=0:a=1,highpass=f=60,loudnorm=I=-18' -ac 1 -ar 24000 -sample_fmt s16 src2.wav")
sh("ffmpeg -loglevel error -y -i cons.wav -af 'highpass=f=60,loudnorm=I=-18' -ac 1 -ar 24000 -sample_fmt s16 cons2.wav")
print("namuna uzunligi:", round(librosa.get_duration(path="src2.wav"), 1), "s")
v1 = json.load(open("gv.json"))["id"]
r = gapi("voices", {"store": True, "voice": {"model": "gemini-3.8-flash-tts", "type": "replicated", "display_name": "D.I.Ibroximov 2 — jonli o'qish", "replicated": {
    "source_audio": {"mime_type": "audio/wav", "data": base64.b64encode(open("src2.wav", "rb").read()).decode()},
    "consent_audio": {"mime_type": "audio/wav", "data": base64.b64encode(open("cons2.wav", "rb").read()).decode()}}}})
v2 = r.get("id"); print("klon2:", v2)
os.makedirs("out", exist_ok=True); json.dump({"id": v2, "name": "D.I.Ibroximov 2", "prev": v1}, open("out/gemini_voice2.json", "w"))
paras = [x.strip() for x in open("diktor_tekshiruv/mma5.txt", encoding="utf-8").read().split("\n") if x.strip()]
def prep(t):
    for a, b in (("UFC", "Yu Ef Si"), ("MMA", "Em Em Ey")): t = t.replace(a, b)
    return uznum.norm(t)
NARR = "Uzbek documentary sports narrator: warm, confident, lively and natural, like a real human presenter; clear pronunciation, natural pauses"
sh("ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=24000:cl=mono -t 0.25 sil.wav")
for tag, vid in (("klon1", v1), ("klon2", v2)):
    parts = []
    for i, p in enumerate(paras):
        r = gapi("interactions", {"model": M, "input": [{"type": "user_input", "content": [{"type": "text", "text": prep(p), "annotations": [{"type": "speech_metadata", "style": NARR}]}]}], "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": vid}]}})
        a = [c["data"] for st in r.get("steps", []) for c in (st.get("content") or []) if c.get("type") == "audio"][-1]
        open(f"{tag}_{i}.bin", "wb").write(base64.b64decode(a)); sh(f"ffmpeg -loglevel error -y -i {tag}_{i}.bin -af silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_threshold=-45dB:stop_duration=0.6 -ac 1 -ar 24000 {tag}_{i}.wav"); parts.append(f"{tag}_{i}.wav"); time.sleep(7)
    open("l.txt", "w").write("".join(f"file '{x}'\nfile 'sil.wav'\n" for x in parts))
    sh(f"ffmpeg -loglevel error -y -f concat -safe 0 -i l.txt -ac 1 -ar 44100 -b:a 128k out/cmp_{tag}.mp3")
open("l.txt", "w").write("".join(f"file '{x}'\n" for x in files))
sh("ffmpeg -loglevel error -y -f concat -safe 0 -i l.txt -ac 1 -ar 44100 -b:a 128k asl.mp3")
def feats(path):
    y, sr = librosa.load(path, sr=16000)
    f0, vf, _ = librosa.pyin(y, fmin=60, fmax=350, sr=sr, frame_length=1024)
    f = f0[~np.isnan(f0)]; st = 12 * np.log2(f / np.median(f))
    rms = librosa.feature.rms(y=y, frame_length=400, hop_length=160)[0]; sil = rms < max(rms.max() * 0.05, 1e-4)
    runs, c = [], 0
    for s in sil:
        if s: c += 1
        else:
            if c: runs.append(c * 0.01)
            c = 0
    pz = [x for x in runs if x >= 0.2]
    return {"davomiylik_s": round(len(y) / sr, 1), "ohang_Hz": round(float(np.median(f)), 1), "ohang_kengligi_yarimton": round(float(np.percentile(st, 95) - np.percentile(st, 5)), 1), "pauzalar": len(pz), "pauza_ortacha_s": round(float(np.mean(pz)) if pz else 0, 2)}
res = {"asl": feats("asl.mp3"), "klon1": feats("out/cmp_klon1.mp3"), "klon2": feats("out/cmp_klon2.mp3")}
print(json.dumps(res, ensure_ascii=False, indent=1)); json.dump(res, open("out/prosodiya.json", "w"), ensure_ascii=False, indent=1)
for n, cap in (("klon1", "Klon 1 (oddiy 19 s namuna)"), ("klon2", "Klon 2 (o'z jonli o'qishidan 29 s namuna)")):
    rr = urllib.request.urlopen(urllib.request.Request(W + "/dkx/send?k=" + k + "&dst=chan&name=" + urllib.parse.quote("namuna_solishtirish_" + n + ".mp3") + "&cap=" + urllib.parse.quote("Solishtirish (5 abzats) · " + cap), data=open(f"out/cmp_{n}.mp3", "rb").read(), method="POST", headers={"user-agent": "gcmp"}), timeout=120).read().decode()
    print(n, "kanalga:", rr[:60])
