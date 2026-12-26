"""Asisten Belajar Pintar
Fitur: 1) Chatbot materi  2) Pembuat kuis otomatis  3) Peringkas dokumen
Jalankan: streamlit run app.py
"""
import json
import os

import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
# Free tier Groq punya batas token per menit, jadi materi dibatasi
MAX_CHARS = int(os.getenv("MAX_CHARS", "10000"))


# ---------- Konfigurasi & helper ----------
def ambil_api_key():
    key = os.getenv("GROQ_API_KEY")
    if key:
        return key
    try:  # untuk Streamlit Community Cloud (Secrets)
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


@st.cache_resource
def buat_client(key: str):
    return Groq(api_key=key)


def panggil_ai(client, pesan, system=None, json_mode=False):
    """pesan: string, atau list berisi {"role": "user"/"assistant", "content": "..."}"""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    if isinstance(pesan, str):
        messages.append({"role": "user", "content": pesan})
    else:
        messages.extend(pesan)
    suhu = 0.4 if json_mode else 0.7
    try:
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        resp = client.chat.completions.create(model=MODEL, messages=messages, temperature=suhu, **kwargs)
    except Exception:
        if not json_mode:
            raise
        # Cadangan: kalau mode JSON ditolak model, coba lagi tanpa mode JSON
        resp = client.chat.completions.create(model=MODEL, messages=messages, temperature=suhu)
    return resp.choices[0].message.content or ""


def baca_file(file) -> str:
    if file.name.lower().endswith(".pdf"):
        reader = PdfReader(file)
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    return file.getvalue().decode("utf-8", errors="ignore")


def bersihkan_json(teks: str):
    teks = teks.strip()
    if teks.startswith("```"):
        teks = teks.strip("`")
        if teks.lower().startswith("json"):
            teks = teks[4:]
    return json.loads(teks.strip())


def valid_kuis(data) -> list:
    hasil = []
    if isinstance(data, dict):
        data = data.get("soal", [])
    for q in data if isinstance(data, list) else []:
        try:
            pilihan = [str(p) for p in q["pilihan"]]
            benar = int(q["jawaban_benar"])
            if len(pilihan) >= 2 and 0 <= benar < len(pilihan):
                hasil.append({
                    "pertanyaan": str(q["pertanyaan"]),
                    "pilihan": pilihan,
                    "jawaban_benar": benar,
                    "pembahasan": str(q.get("pembahasan", "")),
                })
        except (KeyError, TypeError, ValueError):
            continue
    return hasil


# ---------- Tampilan ----------
st.set_page_config(page_title="Asisten Belajar Pintar", page_icon="📘", layout="centered")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800;900&display=swap');

:root {
    --papan: #24463A;
    --papan-gelap: #1D3A30;
    --kertas: #F6F1E1;
    --kertas-gelap: #EAE2C8;
    --kapur: #F1F3EA;
    --kapur-soft: #D9DED0;
    --kayu: #5A3E2B;
    --kayu-gelap: #4A3222;
    --kuning: #F2C94C;
    --kuning-gelap: #D9AE2B;
    --teks: #20281F;
    --teks-soft: #4A5548;
    --benar: #3F7D4E;
    --salah: #B5473A;
}

html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"],
.stMarkdown, .stText, p, label, li, div {
    font-family: 'Nunito', 'Segoe UI', sans-serif;
    color: #FFFFFF;
}
input, textarea, select {
    font-family: 'Nunito', 'Segoe UI', sans-serif;
    color: var(--teks);
}
/* Jangan ganggu ikon bawaan Streamlit */
[data-testid="stIconMaterial"], [data-testid="stIconMaterial"] span,
span.material-symbols-rounded, span.material-icons,
[data-testid="stChatMessageAvatarUser"] svg, [data-testid="stChatMessageAvatarAssistant"] svg,
button[kind="header"] span, [data-testid="stSidebarCollapseButton"] span {
    font-family: 'Material Symbols Rounded', 'Material Icons' !important;
}
h1, h2, h3 {
    font-family: 'Nunito', 'Segoe UI', sans-serif !important;
    color: #FFFFFF;
    font-weight: 800;
    letter-spacing: -0.01em;
}

/* Latar papan tulis */
[data-testid="stAppViewContainer"] {
    background: var(--papan);
}
[data-testid="stApp"], .stApp {
    background: #24463A;
}
[data-testid="stMain"] {
    background: #24463A;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"] button,
[data-testid="stToolbar"] [data-testid="stBaseButton-header"],
[data-testid="stToolbar"] [data-testid="stBaseButton-headerNoPadding"],
[data-testid="stToolbar"] a,
[data-testid="stHeader"] button,
[data-testid="stHeader"] a {
    color: #F1F3EA !important;
}
[data-testid="stToolbar"] button:hover,
[data-testid="stHeader"] button:hover {
    background: rgba(241,243,234,0.12) !important;
    color: #FFFFFF !important;
}
[data-testid="stToolbar"] svg,
[data-testid="stHeader"] svg,
[data-testid="stToolbar"] span,
[data-testid="stHeader"] [data-testid="stBaseButton-header"] span {
    color: #F1F3EA !important;
    fill: #F1F3EA !important;
}
[data-testid="stDecoration"] { display: none; }
#MainMenu { visibility: visible; }
.block-container {
    max-width: 820px;
    padding-top: 1.6rem;
    padding-bottom: 3.5rem;
    background: transparent;
}

/* ===== Header hero ===== */
.hero {
    border-radius: 28px;
    padding: 1.6rem 1.6rem 1.5rem 1.6rem;
    margin: 0.2rem 0 1.4rem 0;
    color: #F1F3EA;
    background: #2B5446;
    border: 2px solid #6E8C7A;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
    position: relative;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
}
.hero.chat, .hero.kuis, .hero.ringkas {
    background: #2B5446;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
}
.hero-text { position: relative; z-index: 1; flex: 1; min-width: 0; }
.hero-badge {
    display: inline-block;
    background: rgba(242,201,76,0.18);
    color: #F2C94C;
    padding: 0.3rem 0.85rem;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 800;
    letter-spacing: 0.03em;
    margin-bottom: 0.7rem;
    border: 1px solid rgba(242,201,76,0.45);
}
.hero-title {
    font-size: 2rem;
    font-weight: 900;
    line-height: 1.15;
    margin: 0 0 0.4rem 0;
    color: #F1F3EA;
    text-shadow: 0 2px 8px rgba(0,0,0,0.10);
}
.hero-sub {
    font-size: 1rem;
    line-height: 1.6;
    margin: 0;
    color: #E7EBE0;
    font-weight: 600;
}
.hero-mascot {
    position: relative;
    z-index: 1;
    width: 118px;
    min-width: 118px;
    height: 118px;
    border-radius: 30px;
    background: rgba(246,241,225,0.12);
    border: 2px solid rgba(241,243,234,0.28);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    backdrop-filter: blur(2px);
    transform: rotate(4deg);
}
.mascot-face {
    width: 58px;
    height: 58px;
    filter: drop-shadow(0 4px 6px rgba(0,0,0,0.15));
    display: block;
}
.mascot-label {
    margin-top: 0.35rem;
    font-size: 0.72rem;
    font-weight: 800;
    color: #20281F;
    background: #F2C94C;
    padding: 0.15rem 0.55rem;
    border-radius: 999px;
    letter-spacing: 0.02em;
}

/* ===== Sidebar ===== */
[data-testid="stSidebar"] {
    background: #5A3E2B;
    border-right: none;
}
[data-testid="stSidebar"] > div:first-child { background: transparent; }
[data-testid="stSidebar"] .block-container { padding-top: 1.6rem; max-width: 100%; }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] span, [data-testid="stSidebar"] small,
[data-testid="stSidebar"] .stMarkdown { color: #FFFFFF !important; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] label,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] span,
[data-testid="stSidebar"] [data-testid="stFileUploader"] label,
[data-testid="stSidebar"] [data-testid="stFileUploader"] label p,
[data-testid="stSidebar"] .stTextArea label p,
[data-testid="stSidebar"] .stTextArea label,
[data-testid="stSidebar"] .stFileUploader label p { color: #FFFFFF !important; }
.sidebar-brand {
    font-size: 1.55rem;
    font-weight: 900;
    color: #FFFFFF;
    margin-bottom: 0.15rem;
    line-height: 1.2;
}
.sidebar-note {
    color: #FFFFFF !important;
    font-size: 0.95rem;
    line-height: 1.6;
    margin-bottom: 1.2rem;
    font-weight: 600;
}
.side-label {
    font-size: 0.76rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #FFFFFF !important;
    margin: 0.2rem 0 0.7rem 0;
}

/* Menu sidebar = tombol pil besar */
[data-testid="stSidebar"] div[role="radiogroup"] { gap: 0.55rem; }
[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 0.85rem 1rem !important;
    border-radius: 999px !important;
    border: 2px solid rgba(246,241,225,0.22) !important;
    margin: 0 !important;
    background: rgba(246,241,225,0.08);
    transition: all 0.15s ease;
    min-height: 48px;
}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background: rgba(246,241,225,0.16);
    transform: translateY(-1px);
}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: #F2C94C !important;
    border-color: #F2C94C !important;
    box-shadow: 0 6px 0 #C9A227, 0 10px 20px rgba(0,0,0,0.12);
    transform: translateY(-2px);
}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
    color: #20281F !important;
    font-weight: 800 !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child { display: none; }
[data-testid="stSidebar"] div[role="radiogroup"] label p {
    font-size: 1rem;
    color: #FFFFFF !important;
    font-weight: 700;
}

/* Sidebar inputs kontras */
[data-testid="stSidebar"] [data-testid="stFileUploader"] section {
    background: #F6F1E1 !important;
    border: 2px dashed #B9A98A !important;
    border-radius: 18px !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploader"] section * { color: #20281F !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] small { color: #4A5548 !important; }
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] small { color: #20281F !important; }
[data-testid="stSidebar"] [data-baseweb="textarea"] > div {
    background: #F6F1E1 !important;
    border: 2px solid #CFC3A2 !important;
    border-radius: 16px !important;
}
[data-testid="stSidebar"] [data-baseweb="textarea"] textarea { color: #20281F !important; -webkit-text-fill-color: #20281F !important; background: #F6F1E1 !important; }
[data-testid="stSidebar"] [data-baseweb="textarea"] textarea::placeholder { color: #6A7263 !important; -webkit-text-fill-color: #6A7263 !important; }
[data-testid="stSidebar"] [data-testid="stFileUploader"] button {
    background: #F2C94C !important; color: #20281F !important; border: none !important;
    border-radius: 999px !important; font-weight: 700 !important;
}
[data-testid="stSidebar"] hr { border-color: rgba(246,241,225,0.25) !important; margin: 1.1rem 0; }

.materi-status {
    font-size: 0.9rem;
    color: #FFFFFF !important;
    margin-top: 0.8rem;
    line-height: 1.6;
    background: rgba(246,241,225,0.10);
    padding: 0.75rem 0.9rem;
    border-radius: 14px;
    border: 1px solid rgba(246,241,225,0.18);
    font-weight: 600;
}

/* ===== Kartu ===== */
.comic-panel {
    background: var(--kertas);
    border: 2px solid #D8CEB3;
    border-radius: 22px;
    padding: 1.3rem 1.35rem;
    margin: 0.8rem 0 1.1rem 0;
    box-shadow: 0 8px 0 #D9D0B8, 0 14px 28px rgba(0,0,0,0.10);
}
.comic-panel.soft {
    background: #F6F1E1;
    border-color: #D8CEB3;
    box-shadow: 0 8px 0 #D9D0B8, 0 14px 28px rgba(0,0,0,0.10);
}
.comic-panel.note {
    background: #F6F1E1;
    border-color: #D8CEB3;
    box-shadow: 0 8px 0 #D9D0B8, 0 14px 28px rgba(0,0,0,0.10);
}
.panel-title {
    font-size: 1.1rem;
    font-weight: 800;
    margin-bottom: 0.55rem;
    color: var(--teks);
}

/* ===== Chat gelembung ===== */
[data-testid="stChatMessage"] {
    border-radius: 22px;
    padding: 1rem 1.1rem;
    margin-bottom: 0.9rem;
    border: 2px solid transparent;
    box-shadow: 0 6px 18px rgba(0,0,0,0.08);
}
[data-testid="stChatMessage"] p { margin-bottom: 0.4rem; line-height: 1.75; color: #20281F !important; }
[data-testid="stChatMessage"] li { color: #20281F !important; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
    background: #F6F1E1;
    border-color: #D8CEB3;
    border-bottom-left-radius: 8px;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background: #ECE4C8;
    border-color: #D2C59A;
    border-bottom-right-radius: 8px;
}
/* Avatar */
[data-testid="stChatMessageAvatarAssistant"] {
    background-color: #3F7D4E !important;
    border-radius: 14px !important;
}
[data-testid="stChatMessageAvatarUser"] {
    background-color: #5A3E2B !important;
    border-radius: 14px !important;
}
[data-testid="stChatMessageAvatarAssistant"] svg,
[data-testid="stChatMessageAvatarUser"] svg { color: #F6F1E1 !important; fill: #F6F1E1 !important; }

.empty-chat {
    text-align: center;
    padding: 2.2rem 1.4rem;
    background: #F6F1E1;
    border: 2px dashed #BFB48F;
    border-radius: 24px;
    color: #4A5548;
    margin: 1rem 0 1.6rem 0;
    box-shadow: 0 8px 20px rgba(0,0,0,0.08);
}
.empty-chat .empty-icon { font-size: 2.4rem; margin-bottom: 0.4rem; }
.empty-chat .empty-title {
    font-size: 1.2rem;
    font-weight: 800;
    color: #20281F;
    margin-bottom: 0.3rem;
}
.empty-chat .empty-hint { font-size: 0.96rem; line-height: 1.7; color: #4A5548; font-weight: 600; }

/* ===== Tombol ===== */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
    font-family: 'Nunito', 'Segoe UI', sans-serif !important;
    font-weight: 800 !important;
    font-size: 0.98rem !important;
    border: 2px solid #D2C59A !important;
    border-radius: 999px !important;
    color: #20281F !important;
    background: #F6F1E1 !important;
    padding: 0.72rem 1.3rem !important;
    min-height: 48px;
    box-shadow: 0 5px 0 #D2C59A, 0 8px 16px rgba(0,0,0,0.08) !important;
    transition: transform 0.08s ease, box-shadow 0.08s ease, background-color 0.15s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {
    background: #EFE8D0 !important;
    border-color: #C6B989 !important;
    transform: translateY(-1px);
}
.stButton > button:active, .stFormSubmitButton > button:active, .stDownloadButton > button:active {
    transform: translateY(4px) !important;
    box-shadow: 0 1px 0 #D2C59A, 0 2px 6px rgba(0,0,0,0.06) !important;
}
.stButton > button:focus-visible, .stFormSubmitButton > button:focus-visible, .stDownloadButton > button:focus-visible,
a:focus-visible, input:focus-visible, textarea:focus-visible {
    outline: 3px solid #F2C94C !important;
    outline-offset: 2px !important;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
    background: #F2C94C !important;
    color: #20281F !important;
    border: 2px solid #D9AE2B !important;
    box-shadow: 0 5px 0 #C9A227, 0 10px 20px rgba(0,0,0,0.12) !important;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
    background: #F6D76A !important;
}
.stButton > button[kind="primary"]:active, .stFormSubmitButton > button[kind="primary"]:active {
    transform: translateY(4px) !important;
    box-shadow: 0 1px 0 #C9A227, 0 4px 10px rgba(0,0,0,0.10) !important;
}
.stButton > button:disabled, .stFormSubmitButton > button:disabled { opacity: 0.6; cursor: not-allowed; transform: none !important; }

/* Chat input */
[data-testid="stBottom"],
[data-testid="stBottom"] > div,
[data-testid="stBottom"] [data-testid="stChatInputContainer"],
[data-testid="stChatInputContainer"],
[data-testid="stBottom"] [data-testid="stVerticalBlock"],
[data-testid="stChatFloatingInputContainer"],
[data-testid="stBottomBlockContainer"] {
    background: #24463A !important;
    background-color: #24463A !important;
}
[data-testid="stBottom"] { border-top: 1px solid rgba(241,243,234,0.12); padding-bottom: 0.5rem; }
[data-testid="stChatInput"] { border-radius: 20px !important; background: transparent !important; }
[data-testid="stChatInput"] > div {
    border: 2px solid #CFC3A2 !important;
    border-radius: 20px !important;
    background: #F6F1E1 !important;
    box-shadow: 0 6px 18px rgba(0,0,0,0.10);
}
[data-testid="stChatInput"] textarea {
    font-family: 'Nunito', 'Segoe UI', sans-serif !important;
    color: #20281F !important;
    -webkit-text-fill-color: #20281F !important;
    font-weight: 600;
    background: #F6F1E1 !important;
}
[data-testid="stChatInput"] textarea::placeholder { color: #6A7263 !important; -webkit-text-fill-color: #6A7263 !important; }
[data-testid="stChatInput"] button { color: #20281F !important; }

/* Input umum */
[data-baseweb="input"] > div, [data-baseweb="base-input"] > div,
[data-baseweb="select"] > div {
    border-radius: 14px !important;
    border-color: #CFC3A2 !important;
    background: #F6F1E1 !important;
}
[data-baseweb="select"] * { color: #20281F !important; -webkit-text-fill-color: #20281F !important; }
[data-baseweb="input"] input { color: #20281F !important; -webkit-text-fill-color: #20281F !important; }
/* dropdown popover */
[data-baseweb="popover"], [data-baseweb="menu"], [data-baseweb="list"] {
    background: #F6F1E1 !important;
}
[data-baseweb="popover"] li, [data-baseweb="menu"] li, [role="option"] {
    background: #F6F1E1 !important;
    color: #20281F !important;
}
[role="option"]:hover, [role="option"][aria-selected="true"] {
    background: #ECE4C8 !important;
    color: #20281F !important;
}

/* ===== Radio kuis = kotak besar ===== */
div[role="radiogroup"] { gap: 0.55rem; }
div[role="radiogroup"] label {
    padding: 0.85rem 1rem !important;
    border-radius: 16px !important;
    border: 2px solid #D2C59A !important;
    background: #FBF8EE;
    font-size: 0.98rem;
    color: #20281F !important;
    font-weight: 600;
    transition: all 0.12s ease;
    min-height: 48px;
}
div[role="radiogroup"] label:hover {
    background: #F2EBD4;
    border-color: #C9B97E !important;
    transform: translateX(2px);
}
div[role="radiogroup"] label:has(input:checked) {
    background: #F7EDC8 !important;
    border-color: #D9AE2B !important;
    box-shadow: 0 4px 0 #E3D08A, 0 8px 16px rgba(0,0,0,0.08);
}
div[role="radiogroup"] label:has(input:checked) p { color: #20281F !important; font-weight: 800 !important; }
div[role="radiogroup"] label p { color: #20281F !important; font-size: 0.98rem; }
div[role="radiogroup"] label[data-disabled="true"],
div[role="radiogroup"] label[aria-disabled="true"] { opacity: 0.85 !important; }
div[role="radiogroup"] label[data-disabled="true"] p,
div[role="radiogroup"] label[aria-disabled="true"] p { color: #20281F !important; -webkit-text-fill-color: #20281F !important; }
/* lingkaran radio tetap terlihat tapi warnanya serasi */
div[role="radiogroup"] label [data-baseweb="radio"] > div:first-child {
    border-color: #8A7A55 !important;
    background: #F6F1E1 !important;
}
div[role="radiogroup"] label:has(input:checked) [data-baseweb="radio"] > div:first-child {
    border-color: #B8891A !important;
    background: #F2C94C !important;
}

/* Metric skor */
[data-testid="stMetric"] {
    background: #F6F1E1;
    border: 2px solid #D2C59A;
    border-radius: 20px;
    padding: 1rem 1rem;
    box-shadow: 0 6px 0 #D9D0B8;
}
[data-testid="stMetricLabel"] p { color: #4A5548 !important; font-weight: 800 !important; }
[data-testid="stMetricValue"] { font-family: 'Nunito', 'Segoe UI', sans-serif !important; color: #20281F !important; font-weight: 900 !important; }

/* Progress bar */
.stProgress > div > div { background: #F2C94C; border-radius: 999px; }
.stProgress > div { background-color: #D8DCCF; border-radius: 999px; height: 0.85rem; }

/* Alert */
[data-testid="stAlert"] { border-radius: 16px; border-width: 2px; font-weight: 600; color: #20281F !important; }
[data-testid="stAlert"] p, [data-testid="stAlert"] li, [data-testid="stAlert"] span,
[data-testid="stAlert"] div, [data-testid="stAlert"] a { color: #20281F !important; }
div[data-baseweb="notification"] { border-radius: 14px !important; }
/* Benar / Salah / Info / Warning */
[data-testid="stAlert"][data-baseweb="notification"] { border: none; }
.stAlert [data-testid="stNotificationContentSuccess"], [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) { }
div[data-testid="stAlertContentSuccess"] { color: #20281F !important; }
div[role="alert"][class*="success"], .stSuccess { background-color: #E7F2E8 !important; }
div[role="alert"][class*="error"], .stError { background-color: #F7EAE8 !important; }
/* Streamlit alert kind-specific */
[data-testid="stAlert"]:has(svg[aria-label="Success"]) { background-color: #E8F3EA !important; border-color: #3F7D4E !important; }
[data-testid="stAlert"]:has(svg[aria-label="Error"]) { background-color: #F8EBE9 !important; border-color: #B5473A !important; }
[data-testid="stAlert"]:has(svg[aria-label="Info"]) { background-color: #EEF3E8 !important; border-color: #7A8F6A !important; }
[data-testid="stAlert"]:has(svg[aria-label="Warning"]) { background-color: #FBF5DD !important; border-color: #D9AE2B !important; }
/* icon tints */
[data-testid="stAlert"]:has(svg[aria-label="Success"]) svg { color: #3F7D4E !important; fill: #3F7D4E !important; }
[data-testid="stAlert"]:has(svg[aria-label="Error"]) svg { color: #B5473A !important; fill: #B5473A !important; }

/* Slider/select labels */
.stSlider label p, [data-testid="stWidgetLabel"] p { color: #FFFFFF !important; font-weight: 700 !important; }
.stSlider [data-testid="stTickBarMin"], .stSlider [data-testid="stTickBarMax"] { color: #FFFFFF !important; }
.stSlider [role="slider"] { background-color: #F2C94C !important; }
.stSlider [data-baseweb="slider"] div[role="presentation"] > div { background: #D8DCCF !important; }

/* File uploader (main) */
[data-testid="stFileUploader"] section { border: 2px dashed #BFB48F; border-radius: 16px; background: #F6F1E1; }
[data-testid="stFileUploader"] section * { color: #20281F !important; }

hr { border: none; border-top: 2px dashed #8FA595; margin: 1.4rem 0; }
.stCaption, [data-testid="stCaptionContainer"] p { color: #FFFFFF !important; font-weight: 600; }
[data-testid="stForm"] { border: none; padding: 0; }

/* Teks umum di area konten (di atas papan hijau) */
.main .block-container > div > p,
.main .block-container > div > span,
.main .block-container p,
.main .block-container span,
.main .block-container label,
.main .block-container li { color: #FFFFFF; }
/* Spinner & status */
[data-testid="stSpinner"] p, [data-testid="stSpinner"] span,
[data-testid="stStatusWidget"] p, [data-testid="stStatusWidget"] span,
.stSpinner > div > div { color: #FFFFFF !important; }
/* caption inside light containers stays dark */
.comic-panel [data-testid="stCaptionContainer"] p,
.comic-panel .stCaption p,
[data-testid="stChatMessage"] [data-testid="stCaptionContainer"] p,
[data-testid="stAlert"] [data-testid="stCaptionContainer"] p,
.empty-chat [data-testid="stCaptionContainer"] p {
    color: #4A5548 !important;
}
/* download button icon/text */
.stDownloadButton > button p, .stDownloadButton > button span { color: #20281F !important; }
/* placeholder text in main text area */
[data-baseweb="textarea"] textarea::placeholder { color: #6A7263 !important; -webkit-text-fill-color: #6A7263 !important; }




/* Judul section di atas area hijau */
.section-title {
    font-size: 1.35rem;
    font-weight: 800;
    color: #FFFFFF !important;
    margin: 0.2rem 0 0.8rem 0;
}
.soal-card {
    background: #F6F1E1;
    border: 2px solid #D8CEB3;
    border-radius: 18px;
    padding: 1rem 1.1rem;
    margin: 0.5rem 0 0.4rem 0;
    box-shadow: 0 6px 0 #D9D0B8;
}
.soal-q, .soal-q strong, .soal-q p, .soal-q span { color: #20281F !important; }
/* ===== Overrides: teks gelap di atas permukaan terang ===== */
.comic-panel, .comic-panel p, .comic-panel span, .comic-panel li, .comic-panel label, .comic-panel div,
.comic-panel h1, .comic-panel h2, .comic-panel h3,
.comic-panel [data-testid="stWidgetLabel"] p,
.comic-panel [data-testid="stWidgetLabel"] label,
.comic-panel .stSlider label p {
    color: #20281F !important;
}
.comic-panel .panel-title { color: #20281F !important; }
.empty-chat, .empty-chat p, .empty-chat span, .empty-chat div { color: #4A5548 !important; }
.empty-chat .empty-title { color: #20281F !important; }
[data-testid="stChatMessage"],
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] span,
[data-testid="stChatMessage"] li,
[data-testid="stChatMessage"] div { color: #20281F !important; }
[data-testid="stChatInput"] textarea,
[data-testid="stChatInput"] input,
[data-testid="stChatInput"] p,
[data-testid="stChatInput"] span,
[data-testid="stChatInput"] div { color: #20281F !important; }
[data-testid="stFileUploader"] section,
[data-testid="stFileUploader"] section *,
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzoneInstructions"] small { color: #20281F !important; }
/* Dropdown/popover (rendered separately) */
[data-baseweb="popover"], [data-baseweb="popover"] *,
[data-baseweb="menu"], [data-baseweb="menu"] *,
[data-baseweb="list"], [data-baseweb="list"] *,
[role="listbox"], [role="listbox"] *,
[role="option"], [role="option"] * {
    color: #20281F !important;
    -webkit-text-fill-color: #20281F !important;
}
[role="option"] { background: #F6F1E1 !important; }
[role="option"]:hover, [role="option"][aria-selected="true"],
li[role="option"]:hover, li[role="option"][aria-selected="true"] {
    background: #ECE4C8 !important;
    color: #20281F !important;
}
[data-baseweb="select"] *, [data-baseweb="input"] input { color: #20281F !important; -webkit-text-fill-color: #20281F !important; }
[data-baseweb="textarea"] textarea { color: #20281F !important; -webkit-text-fill-color: #20281F !important; }
.stButton > button, .stButton > button p, .stButton > button span,
.stFormSubmitButton > button, .stFormSubmitButton > button p, .stFormSubmitButton > button span,
.stDownloadButton > button, .stDownloadButton > button p, .stDownloadButton > button span { color: #20281F !important; }
[data-testid="stAlert"], [data-testid="stAlert"] p, [data-testid="stAlert"] span, [data-testid="stAlert"] li, [data-testid="stAlert"] div, [data-testid="stAlert"] a { color: #20281F !important; }
[data-testid="stMetric"], [data-testid="stMetric"] p, [data-testid="stMetric"] span, [data-testid="stMetric"] div, [data-testid="stMetricLabel"] p { color: #20281F !important; }
[data-testid="stMetricValue"] { color: #20281F !important; }
div[role="radiogroup"] label, div[role="radiogroup"] label p, div[role="radiogroup"] label span, div[role="radiogroup"] label div { color: #20281F !important; }
/* keep sidebar radio selected text dark on yellow */
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p,
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) span { color: #20281F !important; }
/* keep sidebar file uploader inner text dark on cream */
[data-testid="stSidebar"] [data-testid="stFileUploader"] section,
[data-testid="stSidebar"] [data-testid="stFileUploader"] section *,
[data-testid="stSidebar"] [data-testid="stFileUploader"] small,
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] small { color: #20281F !important; }
/* Sidebar textarea: cream bg, dark text */
[data-testid="stSidebar"] [data-baseweb="textarea"] > div,
[data-testid="stSidebar"] [data-baseweb="base-input"] {
    background: #F6F1E1 !important;
}
[data-testid="stSidebar"] [data-baseweb="textarea"] textarea {
    color: #20281F !important;
    -webkit-text-fill-color: #20281F !important;
    background: #F6F1E1 !important;
}
[data-testid="stSidebar"] [data-baseweb="textarea"] textarea::placeholder {
    color: #6B6B5E !important;
    -webkit-text-fill-color: #6B6B5E !important;
    opacity: 1 !important;
}
[data-testid="stSidebar"] [data-testid="stFileUploader"] button,
[data-testid="stSidebar"] [data-testid="stFileUploader"] button * { color: #20281F !important; }
/* keep selectbox/input typed text dark on cream */
[data-baseweb="select"] > div, [data-baseweb="input"] > div { color: #20281F !important; background: #F6F1E1 !important; }
/* widget labels inside light panels stay dark */
.comic-panel [data-testid="stWidgetLabel"] p,
.comic-panel [data-testid="stWidgetLabel"] span,
.comic-panel [data-testid="stWidgetLabel"] label { color: #20281F !important; }

/* Mobile */
@media (max-width: 700px) {
    .block-container { padding-top: 1rem; padding-left: 0.9rem; padding-right: 0.9rem; }
    .hero { padding: 1.2rem 1.1rem; border-radius: 24px; flex-direction: row; }
    .hero-title { font-size: 1.55rem; }
    .hero-sub { font-size: 0.92rem; }
    .hero-mascot { width: 88px; min-width: 88px; height: 88px; border-radius: 24px; }
    .mascot-face { font-size: 2.4rem; }
    .mascot-label { font-size: 0.64rem; }
    .comic-panel { padding: 1rem 1rem; border-radius: 20px; }
    .sidebar-brand { font-size: 1.35rem; }
    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button { width: 100%; }
}
@media (max-width: 420px) {
    .hero { flex-direction: column; align-items: flex-start; }
    .hero-mascot { align-self: flex-end; margin-top: -0.5rem; width: 80px; min-width: 80px; height: 80px; }
    .hero-title { font-size: 1.45rem; }
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

def judul_halaman(judul: str, sub: str = "", ikon: str = "", varian: str = "chat", badge: str = "Belajar Yuk!"):
    st.markdown(
        f"""
<div class=\"hero {varian}\">
  <div class=\"hero-text\">
    <div class=\"hero-badge\">{badge}</div>
    <div class=\"hero-title\">{judul}</div>
    <div class=\"hero-sub\">{sub}</div>
  </div>
  <div class="hero-mascot" aria-hidden="true">
    <svg class="mascot-face" width="56" height="56" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Buku">
      <path d="M4.5 5.75C4.5 4.7835 5.2835 4 6.25 4H19.5V17.25H6.25C5.2835 17.25 4.5 18.0335 4.5 19V5.75Z" fill="#F6F1E1" stroke="#20281F" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M4.5 19C4.5 18.0335 5.2835 17.25 6.25 17.25H19.5V20H6.25C5.2835 20 4.5 19.2165 4.5 18.25V19Z" fill="#F2C94C" stroke="#20281F" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M8 8H15.5" stroke="#5A3E2B" stroke-width="1.4" stroke-linecap="round"/>
      <path d="M8 11H13.5" stroke="#5A3E2B" stroke-width="1.4" stroke-linecap="round"/>
    </svg>
    <div class="mascot-label">SiPintar</div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def kartu_mulai(pesan: str, judul: str = "Belum ada materi"):
    st.markdown(
        f'<div class="comic-panel soft"><div class="panel-title">{judul}</div>'
        f'<div style="font-size:1rem; line-height:1.7; color:#4A5548; font-weight:600;">{pesan}</div></div>',
        unsafe_allow_html=True,
    )


key = ambil_api_key()
if not key:
    judul_halaman("Asisten Belajar Pintar", "Belajar lebih seru, dengan bantuan AI.", "", "chat", "Halo!")
    st.error("API key belum diisi. Buat file .env berisi GROQ_API_KEY=... (lihat README).")
    st.stop()
client = buat_client(key)

# State awal
st.session_state.setdefault("riwayat", [])
st.session_state.setdefault("kuis", [])
st.session_state.setdefault("kuis_id", 0)
st.session_state.setdefault("kuis_diperiksa", False)
st.session_state.setdefault("kuis_jawaban", [])
st.session_state.setdefault("ringkasan_hasil", "")
st.session_state.setdefault("ringkasan_sumber", "")

# Sidebar: menu + materi
with st.sidebar:
    st.markdown('<div class="sidebar-brand">Asisten Belajar</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-note">Teman belajar pintarmu, siap bantu kapan saja!</div>', unsafe_allow_html=True)

    st.markdown('<div class="side-label">MENU</div>', unsafe_allow_html=True)
    menu = st.radio("Pilih fitur", ["Chatbot", "Buat Kuis", "Ringkas Materi"], label_visibility="collapsed")

    st.divider()
    st.markdown('<div class="side-label">MATERI BELAJAR</div>', unsafe_allow_html=True)
    file = st.file_uploader("Upload PDF / TXT", type=["pdf", "txt"])
    tempel = st.text_area("Atau tempel teks materi", height=140, placeholder="Tempel catatan atau materi di sini...")

materi = ""
if file is not None:
    try:
        materi += baca_file(file)
    except Exception as e:
        st.sidebar.error(f"Gagal membaca file: {e}")
if tempel.strip():
    materi += "\n" + tempel
materi = materi.strip()
if len(materi) > MAX_CHARS:
    st.sidebar.warning(f"Materi terlalu panjang, hanya {MAX_CHARS:,} karakter pertama yang dipakai.")
    materi = materi[:MAX_CHARS]
if materi:
    st.sidebar.markdown(f'<div class="materi-status">Materi siap: <b>{len(materi):,}</b> karakter</div>', unsafe_allow_html=True)
else:
    st.sidebar.markdown('<div class="materi-status">Belum ada materi dimuat.</div>', unsafe_allow_html=True)


def butuh_materi():
    if not materi:
        kartu_mulai("Upload file PDF/TXT atau tempel teks materi di sidebar kiri dulu, ya. Setelah itu fitur ini siap dipakai!", "Materi belum dimuat")
        st.stop()


# ---------- Fitur 1: Chatbot ----------
if menu == "Chatbot":
    judul_halaman("Tanya Jawab Materi", "Tanya apa saja dari materi kamu, atau bahas topik umum.", "", "chat", "Mode Chat")

    if not materi:
        kartu_mulai("Upload materi di sidebar agar jawaban lebih tepat. Tanpa materi, kamu tetap bisa bertanya topik umum.")

    system = (
        "Kamu adalah tutor yang sabar dan ramah. Jawab dalam bahasa Indonesia, jelas, "
        "dengan contoh sederhana. Kalau jawaban tidak ada di materi, katakan terus terang."
    )
    if materi:
        system += f"\n\nMATERI BELAJAR:\n{materi}"

    if not st.session_state.riwayat:
        st.markdown(
            '<div class="empty-chat">'
            '<div class="empty-icon" aria-hidden="true"><svg width="44" height="44" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M4 6.5C4 5.11929 5.11929 4 6.5 4H20V17H6.5C5.11929 17 4 18.1193 4 19.5V6.5Z" fill="#F6F1E1" stroke="#5A3E2B" stroke-width="1.5"/><path d="M4 19.5C4 18.1193 5.11929 17 6.5 17H20V20H6.5C5.11929 20 4 18.8807 4 17.5V19.5Z" fill="#F2C94C" stroke="#5A3E2B" stroke-width="1.5"/></svg></div>'
            '<div class="empty-title">Mulai percakapan!</div>'
            '<div class="empty-hint">Contoh: \"Jelaskan ide utama materi ini\" atau \"Buat contoh soal dari bab ini\".</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    for m in st.session_state.riwayat:
        with st.chat_message(m["role"]):
            st.markdown(m["text"])

    if pertanyaan := st.chat_input("Tanyakan sesuatu..."):
        st.session_state.riwayat.append({"role": "user", "text": pertanyaan})
        with st.chat_message("user"):
            st.markdown(pertanyaan)
        pesan = [
            {"role": "user" if m["role"] == "user" else "assistant", "content": m["text"]}
            for m in st.session_state.riwayat
        ]
        with st.chat_message("assistant"):
            try:
                with st.spinner("Sedang menyiapkan jawaban..."):
                    jawab = panggil_ai(client, pesan, system=system)
            except Exception as e:
                jawab = f"Maaf, terjadi error: {e}"
            st.markdown(jawab)
        st.session_state.riwayat.append({"role": "assistant", "text": jawab})

    if st.session_state.riwayat:
        st.write("")
        if st.button("Hapus riwayat chat"):
            st.session_state.riwayat = []
            st.rerun()

# ---------- Fitur 2: Pembuat Kuis ----------
elif menu == "Buat Kuis":
    judul_halaman("Pembuat Kuis Otomatis", "Uji pemahamanmu dengan soal dari materi yang kamu upload.", "", "kuis", "Mode Kuis")
    butuh_materi()

    st.markdown('<div class="section-title">Atur kuismu</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    jumlah = c1.slider("Jumlah soal", 3, 10, 5)
    level = c2.selectbox("Tingkat kesulitan", ["Mudah", "Sedang", "Sulit"], index=1)
    buat = st.button("Buat kuis!", type="primary", use_container_width=True)

    if buat:
        prompt = (
            f"Buat {jumlah} soal pilihan ganda tingkat {level} dari materi di bawah, dalam bahasa Indonesia. "
            "Setiap soal punya 4 pilihan. Balas HANYA dalam format JSON berbentuk {\"soal\": [...]}, tiap elemen berbentuk: "
            '{"pertanyaan": "...", "pilihan": ["...","...","...","..."], '
            '"jawaban_benar": 0, "pembahasan": "..."}. '
            "jawaban_benar adalah nomor indeks pilihan yang benar (mulai dari 0).\n\nMATERI:\n" + materi
        )
        try:
            with st.spinner("Menyusun soal..."):
                data = bersihkan_json(panggil_ai(client, prompt, json_mode=True))
            kuis = valid_kuis(data)
            if not kuis:
                st.error("AI tidak menghasilkan soal yang valid. Coba lagi.")
            else:
                st.session_state.kuis = kuis
                st.session_state.kuis_id += 1
                st.session_state.kuis_diperiksa = False
                st.session_state.kuis_jawaban = []
        except Exception as e:
            st.error(f"Gagal membuat kuis: {e}")

    kuis = st.session_state.kuis
    if kuis:
        qid = st.session_state.kuis_id
        diperiksa = st.session_state.kuis_diperiksa
        st.markdown(f'<div class="side-label" style="color:#FFFFFF !important; margin-top:0.4rem;">SOAL ({len(kuis)} BUTIR)</div>', unsafe_allow_html=True)
        # Pakai form: memilih jawaban tidak memicu loading; baru diproses saat tombol ditekan
        with st.form(f"form_kuis_{qid}", border=False):
            terpilih = []
            for i, q in enumerate(kuis):
                st.markdown(f'<div class="soal-card"><div class="soal-q"><strong>Soal {i + 1}.</strong> {q["pertanyaan"]}</div></div>', unsafe_allow_html=True)
                pilih = st.radio("Jawaban", q["pilihan"], index=None, key=f"jawab_{qid}_{i}",
                                 label_visibility="collapsed", disabled=diperiksa)
                terpilih.append(pilih)
                if diperiksa:
                    tersimpan = st.session_state.kuis_jawaban
                    jawab = tersimpan[i] if i < len(tersimpan) else None
                    benar = q["pilihan"][q["jawaban_benar"]]
                    if jawab == benar:
                        st.success("Benar. Mantap! Jawabanmu tepat.")
                    else:
                        st.error(f"Belum tepat. Jawaban yang benar: {benar}")
                    if q["pembahasan"]:
                        st.caption(f"Pembahasan: {q['pembahasan']}")
                st.markdown('<div style="height:0.4rem"></div>', unsafe_allow_html=True)
            kirim = st.form_submit_button("Periksa jawaban", type="primary", disabled=diperiksa)

        if kirim:
            st.session_state.kuis_jawaban = terpilih  # catat jawaban saat tombol ditekan
            st.session_state.kuis_diperiksa = True
            st.rerun()
        if diperiksa:
            tersimpan = st.session_state.kuis_jawaban
            skor = sum(
                (tersimpan[i] if i < len(tersimpan) else None) == q["pilihan"][q["jawaban_benar"]]
                for i, q in enumerate(kuis)
            )
            total = len(kuis)
            persen = skor / total if total else 0
            st.markdown('<div class="section-title">Hasil kuis</div>', unsafe_allow_html=True)
            st.progress(persen, text=f"Skor: {skor} dari {total} soal ({int(persen*100)}%)")
            st.metric("Skor kamu", f"{skor} / {total}")
            if skor == total:
                st.success("Benar semua. Sempurna!")
            elif persen >= 0.7:
                st.info("Bagus! Pemahamanmu sudah kuat, tinggal sedikit lagi.")
            else:
                st.warning("Belum maksimal. Coba baca lagi materinya lalu ulangi kuis.")

# ---------- Fitur 3: Peringkas ----------
else:
    judul_halaman("Peringkas Materi", "Ringkas materi panjang jadi poin-poin yang mudah dipelajari.", "", "ringkas", "Mode Ringkas")
    butuh_materi()

    st.markdown('<div class="section-title">Pilih gaya ringkasan</div>', unsafe_allow_html=True)
    gaya = st.selectbox("Bentuk ringkasan", [
        "Ringkasan singkat (1-2 paragraf)",
        "Poin-poin penting",
        "Daftar istilah penting beserta artinya",
        "Penjelasan sederhana untuk pemula",
    ])
    ringkas = st.button("Ringkas!", type="primary", use_container_width=True)

    if ringkas:
        prompt = (
            f"Buat: {gaya}, dalam bahasa Indonesia, dari materi berikut. "
            "Jangan menambah informasi di luar materi.\n\nMATERI:\n" + materi
        )
        try:
            with st.spinner("Meringkas materi..."):
                hasil = panggil_ai(client, prompt)
            st.session_state.ringkasan_hasil = hasil
            st.session_state.ringkasan_sumber = gaya
        except Exception as e:
            st.error(f"Gagal meringkas: {e}")

    if st.session_state.ringkasan_hasil:
        st.markdown(
            f'<div class="comic-panel note">'
            f'<div class="panel-title">Hasil ringkasan</div>'
            f'<div style="color:#4A5548;font-size:0.92rem;margin-bottom:0.7rem;font-weight:700;">{st.session_state.ringkasan_sumber}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.markdown(st.session_state.ringkasan_hasil)
        st.download_button("Unduh hasil (.txt)", st.session_state.ringkasan_hasil, file_name="ringkasan.txt")
