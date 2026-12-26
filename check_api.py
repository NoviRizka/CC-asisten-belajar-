"""Cek apakah API key Groq terbaca dan model bisa dipanggil dari dalam container."""
import os
import platform
import time

from dotenv import load_dotenv

load_dotenv()

import groq  # noqa: E402
from groq import Groq  # noqa: E402

model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
key = os.getenv("GROQ_API_KEY", "")

print(f"Python      : {platform.python_version()}")
print(f"Library groq: {groq.__version__}")
print(f"Model       : {model}")

if not key or key.startswith("isi_api_key"):
    print("API key     : BELUM DIISI. Isi GROQ_API_KEY di file .env, lalu jalankan dengan --env-file .env")
    raise SystemExit(1)
print(f"API key     : terbaca ({key[:4]}...{key[-4:]})")

try:
    mulai = time.perf_counter()
    resp = Groq(api_key=key).chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Balas satu kata saja: siap"}],
        max_tokens=10,
    )
    dt = time.perf_counter() - mulai
    print(f"Balasan AI  : {resp.choices[0].message.content.strip()} ({dt:.1f} detik)")
    print("API Groq: OK")
except Exception as e:
    print(f"API Groq: GAGAL -> {e}")
    print("Cek: API key benar? Nama model masih tersedia? Kuota belum habis? Internet aktif?")
    raise SystemExit(1)
