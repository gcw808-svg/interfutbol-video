# INTER DIKTOR — AUDIONI ESHITIB YOZIB OLISH (2026-12-29, Bratan: "o'zing eshitib chiq, tekst bilan solishtir, hato kamchiliklarni tuzat").
# Berilgan audio fayl(lar) o'zbekcha eshitish modeli (islomov/rubaistt_v2_medium, CTranslate2) bilan so'zma-so'z, vaqtlari va ishonch bahosi bilan
# yozib olinadi. Natija artefakt (asr.json) bo'lib saqlanadi. AUDIO — ombordagi fayl yo'li yoki bo'sh joy bilan ajratilgan bir nechta yo'l.
import json, os, re, subprocess
import numpy as np

root = os.environ.get("DK_CACHE", ".dkcache")
hf = "islomov/rubaistt_v2_medium"
ct = os.path.join(root, "ct2_" + re.sub(r"[^A-Za-z0-9]+", "_", hf))
if not os.path.exists(os.path.join(ct, "model.bin")):
    subprocess.run(["ct2-transformers-converter", "--model", hf, "--output_dir", ct, "--quantization", "int8", "--force"], check=True, timeout=1800)
    from huggingface_hub import hf_hub_download
    import shutil
    for fn in ("tokenizer.json", "preprocessor_config.json", "vocab.json", "added_tokens.json", "special_tokens_map.json", "normalizer.json", "merges.txt", "tokenizer_config.json"):
        if not os.path.exists(os.path.join(ct, fn)):
            for repo in (hf, "openai/whisper-medium"):
                try:
                    shutil.copy(hf_hub_download(repo, fn), os.path.join(ct, fn))
                    break
                except Exception:
                    pass
from faster_whisper import WhisperModel

fw = WhisperModel(ct, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
res = {}
paths = []
for a in os.environ["AUDIO"].split():
    if a.startswith("hf:"):  # hf:tekshiruv/<ish>.mp3 — yopiq HF omboridagi diktor natijasi
        from huggingface_hub import hf_hub_download
        paths.append(hf_hub_download("BaxtiyorAxrarov/inter-diktor", a[3:], token=os.environ.get("HF_TOKEN"))); continue
    if not a.startswith("tg:"):
        paths.append(a); continue
    # tg:1147-1175 — ovozlar kanalidagi xabarlardan audio olish; "tg:1147-1175:katta" — faqat eng katta faylni (to'liq matn audiosi)
    import hashlib, json as _j, urllib.request
    rng, _, mode = a[3:].partition(":")
    lo, _, hi = rng.partition("-")
    W = "https://inter-futbol-bot.gcw808.workers.dev"
    key = hashlib.sha256(("ub-" + os.environ["BOT_TOKEN"]).encode()).hexdigest()[:40]
    k = _j.loads(urllib.request.urlopen(urllib.request.Request(W + "/ub/dkkey", data=b"{}", headers={"x-key": key, "content-type": "application/json", "user-agent": "dkasr"}), timeout=120).read())["k"]
    got = []
    os.makedirs("tgaudio", exist_ok=True)
    for m in range(int(lo), int(hi or lo) + 1):
        try:
            b = urllib.request.urlopen(urllib.request.Request(f"{W}/dkx/file?k={k}&m={m}", headers={"user-agent": "dkasr"}), timeout=120).read()
        except Exception:
            continue
        if len(b) < 3000 or b[:4] == b"PK\x03\x04":
            continue
        fp = f"tgaudio/{m}.ogg" if b[:4] == b"OggS" else f"tgaudio/{m}.mp3"; open(fp, "wb").write(b); got.append((len(b), fp))
        print("kanal xabari", m, len(b) // 1024, "KB", flush=True)
    got.sort(reverse=True)
    paths += [fp for _, fp in (got[:1] if mode == "katta" else got)]
for path in paths:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segs, _ = fw.transcribe(np.frombuffer(raw, dtype=np.float32), language="uz", beam_size=5, temperature=0.0, condition_on_previous_text=False, word_timestamps=True, vad_filter=False)
    out = [{"s": round(s.start, 2), "e": round(s.end, 2), "t": s.text.strip(), "w": [[x.word.strip(), round(x.start, 2), round(x.end, 2), round(x.probability, 2)] for x in (s.words or [])]} for s in segs]
    res[path] = out
    print(path, "bo'laklar:", len(out), "so'zlar:", sum(len(x["w"]) for x in out), flush=True)
os.makedirs("out", exist_ok=True)
json.dump(res, open("out/asr.json", "w", encoding="utf-8"), ensure_ascii=False)
