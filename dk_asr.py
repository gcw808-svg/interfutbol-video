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
for path in os.environ["AUDIO"].split():
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segs, _ = fw.transcribe(np.frombuffer(raw, dtype=np.float32), language="uz", beam_size=5, temperature=0.0, condition_on_previous_text=False, word_timestamps=True, vad_filter=False)
    out = [{"s": round(s.start, 2), "e": round(s.end, 2), "t": s.text.strip(), "w": [[x.word.strip(), round(x.start, 2), round(x.end, 2), round(x.probability, 2)] for x in (s.words or [])]} for s in segs]
    res[path] = out
    print(path, "bo'laklar:", len(out), "so'zlar:", sum(len(x["w"]) for x in out), flush=True)
os.makedirs("out", exist_ok=True)
json.dump(res, open("out/asr.json", "w", encoding="utf-8"), ensure_ascii=False)
