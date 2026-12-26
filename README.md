# Asisten Belajar Pintar

Aplikasi belajar berbasis AI (Groq, gratis) dengan tiga fitur: **chatbot materi**, **pembuat kuis otomatis**, dan **peringkas dokumen**. Dijalankan di dalam container Docker.

## Isi folder

| File | Fungsi |
| --- | --- |
| `app.py` | Aplikasi Streamlit (chatbot, kuis, peringkas) |
| `check_api.py` | Mengecek API key Groq dan model dari dalam container |
| `Dockerfile` | Image aplikasi |
| `docker-compose.yml` | Menjalankan aplikasi dengan satu perintah |
| `contoh_materi.txt` | Materi contoh untuk mencoba aplikasi |
| `.env.example` | Contoh file pengaturan API key |
| `.streamlit/config.toml` | Batas upload file (10 MB) |

## How to Run

### A. Persiapan

1. Pastikan syaratnya terpenuhi: Windows 10/11, Docker Desktop terpasang, dan koneksi internet. GPU tidak diperlukan karena model AI berjalan di server Groq.
2. Buka Docker Desktop dan tunggu sampai statusnya *Engine running*. Lalu cek di PowerShell:

   ```powershell
   docker --version
   ```

   Kalau nomor versi muncul, Docker sudah siap.
3. Buat API key gratis di https://console.groq.com/keys (daftar dengan email, tanpa kartu kredit), lalu salin key-nya.
4. Buat file `.env` dari contoh, lalu isi key-nya.

   ```powershell
   copy .env.example .env
   notepad .env
   ```

   Ganti `isi_api_key_kamu_di_sini` dengan key dari Groq, simpan, lalu tutup.

### B. Menjalankan aplikasi

5. Masuk ke folder proyek. Pastikan `dir` menampilkan `Dockerfile`.

   ```powershell
   cd asisten-belajar
   dir
   ```

6. Build image.

   ```powershell
   docker build -t asisten-belajar .
   ```

7. Cek API dari image aplikasi.

   ```powershell
   docker run --rm --env-file .env asisten-belajar python check_api.py
   ```

   Hasilnya harus `API Groq: OK`.
8. Jalankan aplikasi.

   ```powershell
   docker run --rm -p 8501:8501 --env-file .env asisten-belajar
   ```

9. Buka http://localhost:8501 di browser. Di sidebar, upload `contoh_materi.txt` (atau PDF materi kuliah), lalu coba tiga fitur: **Chatbot**, **Buat Kuis**, dan **Ringkas Materi**.
10. Hentikan aplikasi dengan `Ctrl + C`.

Alternatif langkah 6 sampai 8, cukup satu perintah:

```powershell
docker compose up --build
```

### C. Mengunggah ke Docker Hub (opsional)

11. Beri tag dan push (ganti `USERNAME` dengan username Docker Hub).

    ```powershell
    docker login
    docker tag asisten-belajar USERNAME/asisten-belajar:latest
    docker push USERNAME/asisten-belajar:latest
    ```

    File `.env` tidak ikut masuk ke image (lihat `.dockerignore`), jadi API key tetap aman. Siapa pun yang menjalankan image ini memakai API key miliknya sendiri lewat `--env-file`.

## Tanpa Docker (opsional)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Catatan

- Materi yang dikirim ke AI dibatasi sekitar 10.000 karakter pertama karena free tier Groq membatasi token per menit. Ubah lewat `MAX_CHARS` di `.env` kalau perlu.
- Model default: `llama-3.3-70b-versatile`. Kalau muncul error "model not found", ganti `GROQ_MODEL` di `.env` dengan model aktif dari https://console.groq.com/docs/models.
- Error 429 berarti kuota per menit atau per hari habis. Tunggu sebentar lalu coba lagi.
