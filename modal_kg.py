# Kaggle skriptlarini (kg/*.py) Modal'ning pullik, NAVBATSIZ videokartasida ishga tushirish (2026-12-31, Bratan Modal'ga karta uladi;
# sarf chegarasi $10). kgrun.yml gpu=modal bo'lsa Kaggle o'rniga shu ishlatiladi. Skript matni (kalitlar bilan) argument bo'lib keladi va jurnalga chiqmaydi.
import os, subprocess
import modal

app = modal.App("inter-diktor-kg")
image = (modal.Image.debian_slim(python_version="3.11")
         .apt_install("ffmpeg", "git")
         .pip_install("torch", "torchaudio", "f5-tts", "python-docx", "soundfile", "librosa", "transformers", "huggingface_hub", "requests", "numpy"))
hf_cache = modal.Volume.from_name("inter-hf-cache", create_if_missing=True)


@app.function(image=image, gpu="L4", timeout=3 * 3600, volumes={"/root/.cache/huggingface": hf_cache})
def run(src: str):
    os.makedirs("/kaggle/working", exist_ok=True)
    open("/kaggle/working/run.py", "w", encoding="utf-8").write(src)
    try:
        subprocess.run(["python", "/kaggle/working/run.py"], cwd="/kaggle/working", check=False)
    finally:
        hf_cache.commit()


@app.local_entrypoint()
def main(path: str = "k/run.py"):
    run.remote(open(path, encoding="utf-8").read())
