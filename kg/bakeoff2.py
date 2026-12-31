# INTER DIKTOR — O'ZBEKCHA OCHIQ MODELLAR SOLISHTIRUVI №2 (2026-12-31, Bratan: "githubdan qidir, o'zbekcha o'qiydigan
# hamma yo'llardan foydalan, o'zimizning shaxsiy diktorimiz"). Modal L4 videokartasida ishlaydi.
# Bir xil "9-may" xatboshisi, bir xil ovoz namunasi (diktorning o'z namunasi) — har model o'z alohida muhitida (kutubxonalar urishmasin).
# Har natija o'zbekcha ASR bilan qayta eshitiladi (so'zlar aniqligi %) va ohang o'lchanadi; kanalga HARF bilan yuboriladi.
import difflib, json, os, re, subprocess, sys, time, traceback, urllib.parse, urllib.request

K = "__K__"
HF = ""  # maxfiy kalit skriptga qo'yilmaydi; ochiq modellar kalitsiz yuklanadi
ONLY = "__ONLY__".strip()
W = "https://inter-futbol-bot.gcw808.workers.dev"
CHUNKS = [
    "to'qqizinchi may kuni Yu Ef Si uch yuz yigirma sakkiz turnirida yilning eng katta sensatsiyalaridan biri yuz berdi. Shon Strikland bir necha oy davomida Hamzat Chimayev bilan jang qilishni talab qilib, matbuot orqali chempionni keskin provokatsiya qilgandi.",
    "Nihoyat, u o'z imkoniyatiga ega bo'ldi. Jang oldidan Chimayev favorit hisoblanardi. Ammo Strikland besh raund davom etgan og'ir bahsda hakamlarning ikkiga bo'lingan qarori bilan g'alaba qozondi. Hamzat professional faoliyatida ilk bor mag'lubiyatga uchradi.",
    "Biroq eng e'tiborli voqea jangdan keyin yuz berdi. Chimayev raqibiga hurmat ko'rsatib, chempionlik kamarini uning beliga o'zi taqdi. Keyinchalik Hamzat Strikland jang oldidan aytgan gaplari uchun undan uzr so'raganini ma'lum qildi.",
]
NAMES = {"I": "IndexTTS-2.5 Uzbek (kayfiyat boshqaruvi)", "V": "VoxCPM2 Uzbek (Anadil)", "O": "OmniVoice (600 til)",
         "Q": "Qwen3-TTS 0.6B Uzbek", "N": "Navoiy TTS (CosyVoice2)"}
WD = "/kaggle/working"


def sh(c, check=False, t=3600):
    print("+", c[:200], flush=True)
    r = subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t, env={**os.environ, "PYTHONHASHSEED": "0"})
    print((r.stdout or "")[-1200:], (r.stderr or "")[-1500:], flush=True)
    if check and r.returncode:
        raise Exception("buyruq xatosi: " + c[:80] + " :: " + (r.stderr or "")[-400:])
    return r


def get(path, raw=False):
    rq = urllib.request.Request(W + path, headers={"user-agent": "kg"})
    b = urllib.request.urlopen(rq, timeout=120).read()
    return b if raw else json.loads(b)


def post(path, data, hdr=None):
    rq = urllib.request.Request(W + path, data=data, method="POST", headers={"user-agent": "kg", **(hdr or {})})
    return urllib.request.urlopen(rq, timeout=180).read().decode()


def say(t):
    try:
        post("/dkx/say?k=" + K, json.dumps({"text": t}).encode(), {"content-type": "application/json"})
    except Exception as e:
        print("say xato", e, flush=True)


def send(path, cap, name):
    mp3 = path[:-4] + ".mp3"
    sh(f'ffmpeg -loglevel error -y -i "{path}" -ac 1 -ar 44100 -b:a 160k "{mp3}"', True)
    try:
        print(post("/dkx/send?k=" + K + "&name=" + urllib.parse.quote(name) + "&cap=" + urllib.parse.quote(cap), open(mp3, "rb").read())[:200], flush=True)
    except Exception as e:
        print("send xato", e, flush=True)


def venv(name, py="3.11"):
    p = f"{WD}/env_{name}"
    if not os.path.exists(p + "/bin/python"):
        sh(f"uv venv {p} --python {py} 2>&1 | tail -2", True)
    return p + "/bin/python"


TORCH = "--extra-index-url https://download.pytorch.org/whl/cu124 torch==2.6.0 torchaudio==2.6.0"


def run_gen(L, py, code, cwd=WD, t=2400):
    open(f"{WD}/gen_{L}.py", "w").write(code)
    r = sh(f"cd {cwd} && {py} {WD}/gen_{L}.py", t=t)
    ok = all(os.path.exists(f"{WD}/o/{L}_{i}.wav") for i in range(len(CHUNKS)))
    if not ok:
        raise Exception("natija yo'q: " + (r.stderr or r.stdout or "")[-1500:])


HEAD = "import json, sys, os, time\nCH=json.load(open('/kaggle/working/chunks.json'))\nREF='/kaggle/working/ref24.wav'\nREFT=open('/kaggle/working/reft.txt').read().strip()\nREF16='/kaggle/working/ref16.wav'\n"


def m_I():
    os.chdir(WD)
    if not os.path.exists("index-tts"):
        sh("git clone -q https://github.com/index-tts/index-tts.git index-tts && git clone -q https://github.com/oberkayb/index-tts-2.5-ft.git", True)
    d = f"{WD}/index-tts"
    r = sh(f"cd {d} && uv sync --all-extras 2>&1 | tail -25", t=2400)
    py = f"{d}/.venv/bin/python"
    if sh(f"{py} -c 'import torch'").returncode:  # uv sync to'liq o'rnatmagan bo'lsa (1-urinish: torch yo'q edi)
        sh(f"cd {d} && uv sync 2>&1 | tail -25", t=2400)
    if sh(f"{py} -c 'import torch'").returncode:
        sh(f"uv pip install -q --python {py} {TORCH} setuptools", True, t=1800)
        sh(f"cd {d} && uv pip install -q --python {py} -e . 2>&1 | tail -15", t=1800)
    sh(f"cd {d} && uv pip install -q --python {py} huggingface_hub 'huggingface_hub[cli]' && {py} -c \"from huggingface_hub import snapshot_download as s; s('IndexTeam/IndexTTS-2.5', local_dir='checkpoints'); s('openlimi/IndexTTS-2.5-Uzbek-TTS', local_dir='uzbek')\"", True, t=2400)
    sh(f"cd {d} && ls uzbek uzbek/checkpoints 2>&1 | head -30")
    sh(f"cd {d} && uv pip install -q --python {py} -r ../index-tts-2.5-ft/requirements.txt", t=1800)
    ck = sorted([f for f in os.listdir(d + "/uzbek/checkpoints") if f.endswith(".pt")]) if os.path.isdir(d + "/uzbek/checkpoints") else []
    print("uzbek ckpt:", ck, flush=True)
    stepck = "uzbek/checkpoints/step3000.pt" if "step3000.pt" in ck else ("uzbek/checkpoints/" + ck[-1] if ck else "")
    if not os.path.exists(d + "/uzbek/exported/gpt.pth"):
        sh(f"cd {d} && INDEXTTS25_REPO={d} INDEXTTS25_MODEL_DIR={d}/checkpoints {py} ../index-tts-2.5-ft/scripts/export.py --checkpoint {stepck} --output uzbek/exported/gpt.pth --lang uz", True, t=1800)
        sh(f"cd {d} && cp checkpoints/gpt.pth checkpoints/gpt_orig.pth && cp uzbek/exported/gpt.pth checkpoints/gpt.pth", True)
    code = HEAD + """
sys.path.insert(0, '/kaggle/working/index-tts')
from indextts.infer_v2_5 import IndexTTS2
tts = IndexTTS2(cfg_path='checkpoints/config.yaml', model_dir='checkpoints', use_bf16=True)
for i, c in enumerate(CH):
    t0=time.time()
    tts.infer(spk_audio_prompt=REF, text=c.lower(), lang='uz', output_path=f'/kaggle/working/o/I_{i}.wav', emo_vector=[0.3,0,0,0,0,0,0,0.45])
    print('I', i, round(time.time()-t0,1), flush=True)
"""
    run_gen("I", py, code, cwd=d)


def m_V():
    os.chdir(WD)
    py = venv("V")
    # 3 urinish yiqildi (eski PyPI paketi; packaging.licenses; torch 2.6 bilan mos kelmadi) — endi torch'ni VoxCPM o'zi tanlaydi,
    # qurish izolyatsiyasiz va packaging.licenses talab qilmaydigan setuptools bilan
    sh(f"uv pip install -q --python {py} 'setuptools>=78' wheel 'packaging>=25' soundfile safetensors huggingface_hub", True)
    sh(f"uv pip install --python {py} --no-build-isolation 'voxcpm @ git+https://github.com/OpenBMB/VoxCPM.git' 2>&1 | tail -20", True, t=1800)
    # 5-urinish: eng yangi torch'da torch.jit.script yo'q — VoxCPM2 bilan mos torch 2.8 qo'yiladi
    sh(f"uv pip install -q --python {py} --extra-index-url https://download.pytorch.org/whl/cu128 torch==2.8.0 torchaudio==2.8.0", True, t=1800)
    sh(f"{py} -c 'import torch, voxcpm; print(torch.__version__, torch.cuda.is_available())'", True)
    if not os.path.exists("Anadil_Uzbek_TTS"):
        sh(f"{py} -c \"from huggingface_hub import snapshot_download as s; s('Anadilorg/Anadil_Uzbek_TTS', local_dir='Anadil_Uzbek_TTS')\"", True)
    code = HEAD + """
sys.path.insert(0, '/kaggle/working/Anadil_Uzbek_TTS')
import inspect
from inference import AnadilUzbekTTS
tts = AnadilUzbekTTS()
print(inspect.signature(tts.synthesize), flush=True)
for i, c in enumerate(CH):
    t0=time.time()
    kw = dict(reference_wav=REF, out_path=f'/kaggle/working/o/V_{i}.wav', cfg_value=2.0, inference_timesteps=10)
    if 'prompt_text' in str(inspect.signature(tts.synthesize)): kw['prompt_text']=REFT
    tts.synthesize(c, **kw)
    print('V', i, round(time.time()-t0,1), flush=True)
"""
    run_gen("V", py, code, cwd=WD + "/Anadil_Uzbek_TTS")


def m_O():
    py = venv("O")
    sh(f"uv pip install -q --python {py} {TORCH} omnivoice soundfile setuptools", True, t=1800)
    code = HEAD + """
import torch, soundfile as sf
from omnivoice import OmniVoice
m = OmniVoice.from_pretrained('k2-fsa/OmniVoice', device_map='cuda:0', dtype=torch.float16)
for i, c in enumerate(CH):
    t0=time.time()
    try:
        a = m.generate(text=c, ref_audio=REF, ref_text=REFT, language='uz')
    except TypeError:
        a = m.generate(text=c, ref_audio=REF, ref_text=REFT)
    sf.write(f'/kaggle/working/o/O_{i}.wav', a[0], 24000)
    print('O', i, round(time.time()-t0,1), flush=True)
"""
    run_gen("O", py, code)


def m_Q():
    py = venv("Q")
    sh(f"uv pip install -q --python {py} {TORCH} qwen-tts soundfile", True, t=1800)
    code = HEAD + """
import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel
m = Qwen3TTSModel.from_pretrained('mrmuminov/Qwen3-TTS-12Hz-0.6B-Uzbek', device_map='cuda:0', dtype=torch.float32)
for i, c in enumerate(CH):
    t0=time.time()
    wavs, sr = m.generate_voice_clone(text=c, language='Auto', ref_audio=REF, x_vector_only_mode=True, non_streaming_mode=True)
    sf.write(f'/kaggle/working/o/Q_{i}.wav', wavs[0], sr)
    print('Q', i, round(time.time()-t0,1), flush=True)
"""
    run_gen("Q", py, code)


def m_N():
    os.chdir(WD)
    if not os.path.exists("CosyVoice"):
        sh("git clone -q --recursive https://github.com/FunAudioLLM/CosyVoice.git && cd CosyVoice && git checkout -q 074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc && git submodule update --init --recursive", True)
    py = venv("N", "3.10")
    sh(f"uv pip install -q --python {py} --extra-index-url https://download.pytorch.org/whl/cu121 torch==2.3.1 torchaudio==2.3.1", True, t=1800)
    for grp in ("numpy==1.26.4 transformers==4.51.3 huggingface_hub==0.36.2 'setuptools<81' wheel cython",
                "HyperPyYAML==1.2.3 omegaconf==2.3.0 hydra-core==1.3.2 conformer==0.3.2 diffusers==0.29.0 inflect==7.3.1 librosa==0.10.2 lightning==2.2.4 x-transformers==2.11.24 rich soundfile==0.12.1 protobuf==4.25 pydantic==2.7.0",
                "modelscope==1.20.0 onnx==1.16.0 onnxruntime-gpu==1.18.0 wetext==0.0.4 gdown wget networkx==3.1 matplotlib pyarrow",
                "openai-whisper", "pyworld==0.3.4"):
        sh(f"uv pip install -q --python {py} {grp}")
    sh(f"uv pip install -q --python {py} 'setuptools<81'")
    sh(f"{py} -c \"from huggingface_hub import snapshot_download as s; s('aisha-org/navoiy-tts', local_dir='navoiy-tts'); s('FunAudioLLM/CosyVoice2-0.5B', local_dir='CosyVoice/pretrained_models/CosyVoice2-0.5B')\"", True, t=1800)
    sh("ls navoiy-tts")
    for i, c in enumerate(CHUNKS):
        sh(f'{py} navoiy-tts/inference.py --cosyvoice-dir CosyVoice --base-model-dir CosyVoice/pretrained_models/CosyVoice2-0.5B --checkpoint navoiy-tts/emotion_600h_joint.pt --reference ref24.wav --text "{c}" --emotion calm --output o/N_{i}.wav', t=900)
    if not all(os.path.exists(f"o/N_{i}.wav") for i in range(len(CHUNKS))):
        raise Exception("Navoiy natija bermadi")


def main():
    os.makedirs(WD + "/o", exist_ok=True)
    os.chdir(WD)
    sh("nvidia-smi | head -12; pip install -q uv huggingface_hub transformers librosa soundfile 2>&1 | tail -1")
    json.dump(CHUNKS, open("chunks.json", "w"))
    # D.I.Ibroximovning O'Z jonli o'qishi (botga shaxsiy yuborilgan, ochiq omborga yuklanmaydi): 2-abzats, aniq matni bilan.
    # 1-urinishda botdagi eski F5 namunasi ishlatilgan edi — Bratan natijani 0 ga baholadi.
    L = get(f"/dkx/plist?k={K}")
    print("botdagi yozuvlar:", [(x["i"], x["d"]) for x in L[:8]], flush=True)
    asl = list(reversed(L[:5]))
    open("ref_src", "wb").write(get(f"/dkx/pfile?k={K}&i={asl[1]['i']}", True))
    reft = "Mag'lubiyatsiz chempionlar taxtidan tushirildi, faoliyati tugadi deb hisoblangan veteranlar yana cho'qqiga qaytdi. Besh yil kutilgan Konor Makgregorning qaytishi esa bir daqiqadan sal ko'proq davom etdi."
    sh("ffmpeg -loglevel error -y -i ref_src -af 'highpass=f=60,loudnorm=I=-18' -ac 1 -ar 24000 ref24.wav && ffmpeg -loglevel error -y -i ref24.wav -ac 1 -ar 16000 ref16.wav", True)
    sh("ffprobe -v error -show_entries format=duration -of csv=p=0 ref24.wav")
    import torch
    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", model="islomov/rubaistt_v2_medium", device=0)
    print("namuna eshitildi:", asr("ref16.wav", generate_kwargs={"language": "uz", "task": "transcribe"})["text"].strip(), flush=True)
    open("reft.txt", "w").write(reft)
    del asr
    torch.cuda.empty_cache()
    done, info = [], {}
    for L, fn in (("I", m_I), ("O", m_O), ("V", m_V)):  # Q — ruxsatli (gated), N — Bratan 0 baho berdi
        if ONLY and L not in ONLY:
            continue
        t0 = time.time()
        try:
            fn()
            done.append(L)
            info[L] = {"vaqt": round(time.time() - t0)}
            print(f"=== {L} TAYYOR {round(time.time() - t0)} s", flush=True)
        except Exception:
            print(f"=== {L} ISHLAMADI: " + traceback.format_exc()[-2000:], flush=True)
        os.chdir(WD)
    # birlashtirish (xatboshilar orasida 0.6 s) + tekshiruv
    import librosa, numpy as np, soundfile as sf
    asr = pipeline("automatic-speech-recognition", model="islomov/rubaistt_v2_medium", device=0)
    nk = lambda x: re.sub(r"[^a-z0-9 ]+", "", re.sub(r"[‘’ʻʼ`']", "", x.lower())).split()
    full = " ".join(CHUNKS)
    res = {}
    for L in done:
        parts = []
        for i in range(len(CHUNKS)):
            y, _ = librosa.load(f"o/{L}_{i}.wav", sr=24000)
            parts += [y, np.zeros(int(0.6 * 24000))]
        y = np.concatenate(parts[:-1])
        sf.write(f"o/{L}.wav", y, 24000)
        sf.write(f"o/{L}_16.wav", librosa.resample(y, orig_sr=24000, target_sr=16000), 16000)
        h = asr(f"o/{L}_16.wav", chunk_length_s=30, generate_kwargs={"language": "uz", "task": "transcribe"})["text"]
        a, b = nk(full), nk(h)
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        miss = [" ".join(a[i1:i2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("replace", "delete")]
        f0, vf, _ = librosa.pyin(librosa.resample(y, orig_sr=24000, target_sr=16000), fmin=60, fmax=300, sr=16000)
        f0 = f0[~np.isnan(f0)]
        rng = float(12 * np.log2(np.percentile(f0, 95) / np.percentile(f0, 5))) if len(f0) > 10 else 0
        res[L] = {"aniqlik": round(sm.ratio() * 100), "davomiylik": round(len(y) / 24000, 1), "ohang_oraligi": round(rng, 1), "xato_joylar": miss[:12], "eshitilgan": h[:900], **info.get(L, {})}
        print("NATIJA", L, json.dumps(res[L], ensure_ascii=False), flush=True)
    print("JAMI:", json.dumps({L: (NAMES[L], res[L]["aniqlik"]) for L in res}, ensure_ascii=False), flush=True)
    if res:
        say("🎙 Yangi o'zbekcha modellar sinovi №2 (9-may xatboshisi, D.I.Ibroximovning o'z jonli o'qishidan namuna bilan). Har harf — boshqa model. Qaysi biri Dilshodga va jonli o'qishga ko'proq o'xshashini ayting.")
        for L in res:
            send(f"o/{L}.wav", f"Namuna {L} — so'zlar aniqligi {res[L]['aniqlik']}%", f"bake2_{L}.mp3")
    print("TUGADI", flush=True)


main()
