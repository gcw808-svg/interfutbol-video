# INTER DIKTOR — OVOZLAR BAZASINI BIRMA-BIR ESHITIB TEKSHIRISH (2026-12-29, Bratan: "ovozlar bazasini birma-bir yozuvlarni eshitib chiq, xato kamchiliklarni tuzat").
# Hugging Face'dagi o'qitish to'plamlari (data/<ovoz>/*.zip) dagi HAR BIR bo'lak o'zbekcha eshitish modeli bilan eshitiladi va uning matni (oqilishi) bilan
# solishtiriladi. Matni ovoziga mos kelmaydigan, boshi/oxiri kesilgan yoki ortiqcha so'zli bo'laklar o'qitishni buzadi (diktor o'zidan so'z qo'shadi,
# so'zni yutadi) — shular ro'yxati artefakt (baza_<shard>.csv) bo'lib chiqadi. SHARD/NSHARD — ishni bir nechta parallel ishchiga bo'lish uchun.
import csv, difflib, io, os, re, subprocess, zipfile
import numpy as np
import soundfile as sf
from huggingface_hub import HfApi, hf_hub_download

VOICE = os.environ.get("VOICE", "kozim_komilov")
SHARD, NSHARD = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARD", "1"))
HF = os.environ["HF_TOKEN"]
root = os.environ.get("DK_CACHE", ".dkcache")
hfm = "islomov/rubaistt_v2_medium"
ct = os.path.join(root, "ct2_" + re.sub(r"[^A-Za-z0-9]+", "_", hfm))
if not os.path.exists(os.path.join(ct, "model.bin")):
    subprocess.run(["ct2-transformers-converter", "--model", hfm, "--output_dir", ct, "--quantization", "int8", "--force"], check=True, timeout=1800)
    import shutil
    for fn in ("tokenizer.json", "preprocessor_config.json", "vocab.json", "added_tokens.json", "special_tokens_map.json", "normalizer.json", "merges.txt", "tokenizer_config.json"):
        if not os.path.exists(os.path.join(ct, fn)):
            for repo in (hfm, "openai/whisper-medium"):
                try:
                    shutil.copy(hf_hub_download(repo, fn), os.path.join(ct, fn))
                    break
                except Exception:
                    pass
from faster_whisper import WhisperModel

fw = WhisperModel(ct, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
CYR = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "s", "ч": "ch", "ш": "sh", "ъ": "", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ё": "yo", "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h"}


def words(t):
    t = "".join(CYR.get(ch, ch) for ch in t.lower())
    return re.sub(r"[^a-z0-9 ]+", " ", re.sub(r"[‘’ʻʼ`']", "", t)).split()


api = HfApi(token=HF)
repo = api.whoami()["name"] + "/inter-diktor"
zips = sorted(f for f in api.list_repo_files(repo) if f.startswith(f"data/{VOICE}/") and f.endswith(".zip"))
mine = [z for i, z in enumerate(zips) if i % NSHARD == SHARD]
print("to'plamlar:", len(zips), "shu ishchida:", len(mine), flush=True)
os.makedirs("out", exist_ok=True)
rows = []
for zf in mine:
    zp = hf_hub_download(repo, zf, token=HF)
    sid = os.path.basename(zf)[:-4]
    with zipfile.ZipFile(zp) as z:
        meta = list(csv.reader(z.read("metadata.csv").decode("utf-8").splitlines(), delimiter="|"))
        for r in meta[1:]:
            if len(r) < 3 or not r[2].strip():
                continue
            try:
                x, sr = sf.read(io.BytesIO(z.read(r[0])), dtype="float32", always_2d=True)
            except Exception:
                rows.append([sid, r[0], 0, 0.0, 0, 0, 0, "fayl o'qilmadi", r[2], ""])
                continue
            x = x.mean(1)
            dur = len(x) / sr
            y = np.interp(np.arange(0, len(x), sr / 16000.0), np.arange(len(x)), x).astype(np.float32) if sr != 16000 else x
            segs, _ = fw.transcribe(y, language="uz", beam_size=5, temperature=0.0, condition_on_previous_text=False, vad_filter=False)
            heard = " ".join(s.text.strip() for s in segs)
            we, wh = words(r[2]), words(heard)
            sm = difflib.SequenceMatcher(None, we, wh, autojunk=False)
            ins = dele = rep = 0
            for tag, a1, a2, b1, b2 in sm.get_opcodes():
                if tag == "insert":
                    ins += b2 - b1
                elif tag == "delete":
                    dele += a2 - a1
                elif tag == "replace":
                    rep += max(a2 - a1, b2 - b1)
            sim = difflib.SequenceMatcher(None, "".join(we), "".join(wh), autojunk=False).ratio()
            # boshi/oxiri kesilganmi: matnning birinchi/oxirgi so'zi eshitilmagan
            cut = []
            if we and wh and we[0][:3] != wh[0][:3]:
                cut.append("boshi")
            if we and wh and we[-1][:3] != wh[-1][:3]:
                cut.append("oxiri")
            rows.append([sid, r[0], round(dur, 2), round(sim, 3), ins, dele, rep, ",".join(cut), r[2], heard])
    print(sid, "tayyor, jami bo'lak:", len(rows), flush=True)
with open(f"out/baza_{SHARD}.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="|")
    w.writerow(["toplam", "fayl", "soniya", "oxshashlik", "ortiqcha_soz", "tushgan_soz", "almashgan_soz", "kesilgan", "matn", "eshitilgani"])
    w.writerows(rows)
print("bo'laklar:", len(rows), "o'rtacha o'xshashlik:", round(float(np.mean([r[3] for r in rows])) if rows else 0, 3), flush=True)
