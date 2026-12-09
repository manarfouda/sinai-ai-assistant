import os
import json
import streamlit as st
import requests
import html
from urllib.parse import quote

# ================= PAGE CONFIG =================
st.set_page_config(
    page_title="Sinai AI | University Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ================= N8N CONFIGURATION =================
# Questions go Streamlit -> n8n Production Webhook -> (n8n calls FastAPI /ask).
# The URL is NOT hardcoded here. Set it in .streamlit/secrets.toml
# or as the N8N_WEBHOOK_URL environment variable.
def get_setting(name, default=None):
    try:
        value = st.secrets[name]
    except Exception:  # no secrets file / key missing
        value = None
    return value or os.environ.get(name) or default


N8N_WEBHOOK_URL = get_setting("N8N_WEBHOOK_URL")
N8N_TIMEOUT = int(get_setting("N8N_TIMEOUT_SECONDS", 120))

# APP_MODE="cloud": answer inside this app (public site, no n8n / FastAPI).
# Anything else: the original n8n flow.
APP_MODE = get_setting("APP_MODE", "n8n")


def ask_direct(question, regulation_type, t):
    """Same steps as the FastAPI /ask endpoint. Returns (answer, error)."""
    try:
        os.environ["APP_MODE"] = "cloud"
        from backend.llm import generate_answer, translate_question_for_search
        from backend.retriever import search_regulation

        search_question = translate_question_for_search(question)
        chunks = search_regulation(search_question, regulation_type=regulation_type)
        return generate_answer(question, chunks), None
    except Exception as error:
        print("Direct Error:", error)
        return None, t["err_direct"]


def ask_n8n(question, regulation_type, t):
    """Send the question to the n8n production webhook.

    Returns (answer, None) on success or (None, user_facing_error_message).
    Error messages never include the webhook URL.
    """
    if not N8N_WEBHOOK_URL:
        return None, t["err_not_configured"]

    try:
        response = requests.post(
            N8N_WEBHOOK_URL,
            json={"question": question, "regulation_type": regulation_type},
            # ngrok free domains show an HTML warning page to browsers;
            # this header makes API calls skip it. It is not a secret.
            headers={"ngrok-skip-browser-warning": "true"},
            timeout=N8N_TIMEOUT,
        )
    except requests.exceptions.Timeout:
        return None, t["err_timeout"]
    except requests.exceptions.RequestException:
        return None, t["connection_error"]

    if response.status_code == 404:
        # n8n answers 404 when the workflow is inactive / path is unregistered
        return None, t["err_inactive"]
    if response.status_code >= 400:
        return None, t["err_http"].format(code=response.status_code)

    try:
        # decode explicitly as UTF-8 so Arabic is never mangled
        data = json.loads(response.content.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, t["err_invalid"]

    # n8n can wrap a single item in a list; accept that, nothing else.
    if isinstance(data, list) and len(data) == 1:
        data = data[0]

    if not isinstance(data, dict) or "answer" not in data:
        return None, t["err_invalid"]

    answer = data["answer"]
    if not isinstance(answer, str) or not answer.strip():
        return None, t["err_empty"]

    return answer, None

# ================= SESSION STATE =================
if "messages" not in st.session_state:
    st.session_state.messages = []

if "language" not in st.session_state:
    st.session_state.language = "English"

if "active_section" not in st.session_state:
    st.session_state.active_section = "assistant"

if "regulation_type" not in st.session_state:
    st.session_state.regulation_type = "old"

# ================= TRANSLATIONS =================
LANG = {
    "English": {
        "title": "Sinai AI Assistant",
        "subtitle": "Your intelligent guide to university regulations.",
        "welcome": "Welcome to Sinai AI",
        "welcome_text": "Ask questions and get reliable answers based on official university regulations.",
        "academic": "Academic Information",
        "regulations": "Regulations",
        "assistant": "AI Assistant",
        "settings": "Settings",
        "faculty": "Faculty of Information Technology and Computer Science",
        "language": "Interface Language",
        "version": "Regulation Version",
        "available": "Both regulation versions are available.",
        "old_regulation": "Old Regulation",
        "new_regulation": "New Regulation",
        "question": "Ask about university regulations...",
        "searching": "Searching university regulations...",
        "connection_error": "Unable to reach the n8n service. Please check that n8n and its tunnel are running, then try again.",
        "err_not_configured": "The n8n webhook is not configured. Set N8N_WEBHOOK_URL in .streamlit/secrets.toml or as an environment variable.",
        "err_timeout": "The request timed out before n8n answered. Please try again in a moment.",
        "err_inactive": "n8n could not find this webhook (404). Make sure the workflow is Active and you are using the Production URL.",
        "err_http": "n8n returned an error (HTTP {code}). Please check the workflow's latest execution.",
        "err_invalid": "n8n replied, but not with the expected format {\"answer\": \"...\"}. Please check the Respond to Webhook node.",
        "err_empty": "n8n replied with an empty answer. Please check the workflow's latest execution.",
        "err_direct": "Something went wrong while answering. Please try again in a moment.",
        "new_chat": "Clear Chat",
        "chat_title": "Ask Your Question",
        "chat_desc": "Our AI assistant will help you understand university regulations.",
        "academic_desc": "Explore academic information about the faculty.",
        "reg_desc": "Choose the regulation version you want to ask about.",
        "settings_desc": "Customize your dashboard experience.",
        "footer": "Sinai University | Faculty of Information Technology and Computer Science",
        "powered": "Powered by AI • RAG • FastAPI • Qdrant",
        "coming": "Older Regulation (Coming Soon)",
        "empty": "No messages yet. Start by asking a question!",
        "selected": "Currently selected",
        "open": "Open"
    },
    "العربية": {
        "title": "مساعد سيناء الذكي",
        "subtitle": "مساعدك الذكي لفهم لوائح الجامعة.",
        "welcome": "أهلاً بك في Sinai AI",
        "welcome_text": "اسأل عن لوائح الجامعة واحصل على إجابات مستندة إلى المستندات الرسمية.",
        "academic": "المعلومات الأكاديمية",
        "regulations": "اللوائح",
        "assistant": "المساعد الذكي",
        "settings": "الإعدادات",
        "faculty": "كلية تكنولوجيا المعلومات وعلوم الحاسب",
        "language": "لغة الواجهة",
        "version": "إصدار اللائحة",
        "available": "يمكنك الاختيار بين نسختي اللائحة.",
        "old_regulation": "اللائحة القديمة",
        "new_regulation": "اللائحة الجديدة",
        "question": "اسأل عن لوائح الجامعة...",
        "searching": "جاري البحث في لوائح الجامعة...",
        "connection_error": "تعذر الوصول إلى خدمة n8n. تأكد من تشغيل n8n والنفق (tunnel) ثم حاول مرة أخرى.",
        "err_not_configured": "رابط webhook الخاص بـ n8n غير مضبوط. أضف N8N_WEBHOOK_URL في ملف .streamlit/secrets.toml أو كمتغير بيئة.",
        "err_timeout": "انتهت مهلة الطلب قبل أن يرد n8n. حاول مرة أخرى بعد قليل.",
        "err_inactive": "لم يجد n8n هذا الـ webhook (404). تأكد أن الـ workflow مفعّل (Active) وأنك تستخدم رابط Production.",
        "err_http": "أرجع n8n خطأ (HTTP {code}). راجع آخر تنفيذ للـ workflow.",
        "err_invalid": "رد n8n بصيغة غير متوقعة. المطلوب {\"answer\": \"...\"}. راجع عقدة Respond to Webhook.",
        "err_empty": "رد n8n بإجابة فارغة. راجع آخر تنفيذ للـ workflow.",
        "err_direct": "حدث خطأ أثناء تجهيز الإجابة. حاول مرة أخرى بعد قليل.",
        "new_chat": "مسح المحادثة",
        "chat_title": "اكتب سؤالك",
        "chat_desc": "المساعد الذكي هيساعدك تفهم لوائح الجامعة.",
        "academic_desc": "تعرف على المعلومات الأكاديمية الخاصة بالكلية.",
        "reg_desc": "اختر إصدار اللائحة الذي تريد الاستفسار عنه.",
        "settings_desc": "خصص تجربة استخدام لوحة التحكم.",
        "footer": "جامعة سيناء | كلية تكنولوجيا المعلومات وعلوم الحاسب",
        "powered": "مدعوم بالذكاء الاصطناعي • RAG • FastAPI • Qdrant",
        "coming": "اللائحة القديمة (قريبًا)",
        "empty": "لا توجد رسائل حتى الآن. ابدأ بكتابة سؤالك!",
        "selected": "القسم المحدد حاليًا",
        "open": "فتح"
    }
}

t = LANG[st.session_state.language]
is_arabic = st.session_state.language == "العربية"
direction = "rtl" if is_arabic else "ltr"

# ================= BACKGROUND ARTWORK =================
# A faint, hand-placed Computer Science motif (code glyphs, binary, grid).
# It lives in the page background itself, so it can never cover content.
BG_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 1000' preserveAspectRatio='xMidYMid slice'>
<defs>
<pattern id='g' width='48' height='48' patternUnits='userSpaceOnUse'>
<path d='M48 0H0V48' fill='none' stroke='#1B3B59' stroke-opacity='0.05' stroke-width='1'/>
</pattern>
<radialGradient id='f' cx='0.5' cy='0.3' r='0.8'>
<stop offset='0.3' stop-color='#fff' stop-opacity='0'/>
<stop offset='1' stop-color='#fff' stop-opacity='1'/>
</radialGradient>
</defs>
<rect width='1600' height='1000' fill='url(#g)'/>
<rect width='1600' height='1000' fill='url(#f)'/>
<g font-family='ui-monospace,Menlo,Consolas,monospace' fill='#1B3B59'>
<text x='360' y='960' font-size='110' font-weight='700' fill-opacity='0.055'>[ ]</text>
<text x='520' y='925' font-size='15' fill-opacity='0.12' letter-spacing='2'>def ask(question):</text>
<text x='544' y='949' font-size='15' fill-opacity='0.09' letter-spacing='2'>return rag(question)</text>
<text x='520' y='973' font-size='15' fill-opacity='0.065' letter-spacing='2'>while True: learn()</text>
<text x='930' y='965' font-size='58' font-weight='700' fill-opacity='0.045'>&lt;/&gt;  { }  λ</text>
<text x='1110' y='925' font-size='14' fill-opacity='0.11' letter-spacing='3'>01001101 01010011</text>
<text x='1110' y='947' font-size='14' fill-opacity='0.08' letter-spacing='3'>10110010 01110100</text>
</g>
</svg>"""

BG_URL = "data:image/svg+xml;utf8," + quote(BG_SVG)

# ================= CUSTOM CSS =================
# NOTE: this is a plain string (not an f-string) on purpose. Every CSS brace
# is a normal brace, so a missing "}" can no longer be hidden by brace
# doubling, which is what broke the previous version.
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700;800&display=swap');

/* Registered property so the glow angle can be animated smoothly */
@property --glow-angle {
    syntax: '<angle>';
    initial-value: 0deg;
    inherits: false;
}

@keyframes glowSpin {
    to { --glow-angle: 360deg; }
}

@keyframes glowPulse {
    0%, 100% { box-shadow: 0 0 14px rgba(var(--glow), .40), 0 0 32px rgba(var(--glow), .18); }
    50%      { box-shadow: 0 0 20px rgba(var(--glow), .62), 0 0 44px rgba(var(--glow), .30); }
}

/* ================= BASE ================= */

.stApp, .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp label, .stApp li, .stApp button, .stApp input, .stApp textarea,
.stApp [data-testid="stMarkdownContainer"] {
    font-family: 'Cairo', 'Segoe UI', sans-serif;
}

.stApp {
    background-color: #F3F6FA;
    background-image:
        radial-gradient(900px 520px at 88% -8%, rgba(47,107,255,0.13), transparent 62%),
        radial-gradient(700px 480px at 6% 102%, rgba(214,173,89,0.13), transparent 60%),
        radial-gradient(800px 420px at 40% -10%, rgba(20,45,70,0.10), transparent 70%),
        linear-gradient(180deg, #DFE8F3 0%, #EDF2F8 320px, #F6F8FB 100%);
    background-size: auto, auto, auto, auto, auto;
    background-attachment: fixed;
    background-repeat: no-repeat;
}

/* The CS artwork is pinned to the main pane (not the whole window), so the
   sidebar can never cover it and it never reads as stray fragments. */
[data-testid="stMain"] {
    background-image: url("__BG_URL__");
    background-size: cover;
    background-position: center bottom;
    background-repeat: no-repeat;
    background-attachment: scroll;
}

[data-testid="stHeader"] { background: transparent; }

/* Hide the Fork / GitHub / menu buttons Streamlit adds to the top bar */
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
.stAppDeployButton,
.stDeployButton {
    display: none !important;
}

/* Streamlit's own toolbar stays readable even when the OS is in dark mode */
[data-testid="stToolbar"],
[data-testid="stToolbar"] * {
    color: #193B59 !important;
}

.block-container {
    padding-top: 2.4rem;
    max-width: 1280px;
}

/* ================= SIDEBAR ================= */

[data-testid="stSidebar"] {
    background: #142D46;
    border-right: 1px solid rgba(214,173,89,0.30);
}

[data-testid="stSidebar"] > div:first-child {
    background:
        radial-gradient(420px 260px at 50% -40px, rgba(214,173,89,0.20), transparent 70%),
        linear-gradient(180deg, #0F2338 0%, #17324D 55%, #1D4062 100%);
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h1,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    color: #F5F7FA !important;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
    color: #F0D99F !important;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.55;
    padding: 0;
    letter-spacing: .2px;
}

[data-testid="stSidebar"] [data-testid="stImage"] {
    display: flex;
    justify-content: center;
    margin-top: 12px;
}

[data-testid="stSidebar"] [data-testid="stImage"] img {
    filter: drop-shadow(0 6px 16px rgba(0,0,0,0.40));
}

.brand {
    text-align: center;
    padding: 10px 5px 15px 5px;
}

.brand h2 {
    color: #FFFFFF;
    font-size: 28px;
    font-weight: 800;
    margin: 8px 0 0 0;
    padding: 0;
    letter-spacing: .5px;
}

.brand p {
    color: #C8D6E5;
    font-size: 12px;
    letter-spacing: 1.4px;
    text-transform: uppercase;
}

/* Gold fading separators */
[data-testid="stSidebar"] hr {
    border: 0;
    height: 1px;
    background: linear-gradient(90deg, transparent, #D6AD59, transparent);
    opacity: .75;
}

/* Sidebar select boxes
   (Streamlit 1.67 renders these with React Aria: role="group" + input,
    older versions used BaseWeb, so both are covered.) */
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"],
[data-testid="stSidebar"] [data-baseweb="select"] > div {
    background: #203F5C !important;
    border: 1px solid #55718B !important;
    border-radius: 10px;
    color: #FFFFFF !important;
    transition: border-color .2s ease, box-shadow .2s ease;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"]:hover {
    border-color: #D6AD59 !important;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"]:focus-within {
    border-color: #D6AD59 !important;
    box-shadow: 0 0 0 3px rgba(214,173,89,0.30);
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] input,
[data-testid="stSidebar"] [data-baseweb="select"] * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF;
    background: transparent;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] svg {
    fill: #F0D99F;
    color: #F0D99F;
}

/* Disabled (older regulation, coming soon): visibly muted but still legible */
[data-testid="stSidebar"] [data-testid="stSelectbox"] input:disabled {
    -webkit-text-fill-color: #AFC0D2;
    color: #AFC0D2 !important;
    opacity: 1;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"]:has(input:disabled) {
    background: rgba(32,63,92,0.55) !important;
    border-style: dashed !important;
    cursor: not-allowed;
}

/* Sidebar info box */
[data-testid="stSidebar"] [data-testid="stAlert"],
[data-testid="stSidebar"] [data-testid="stAlertContainer"] {
    background: #234A6E !important;
    border: 1px solid rgba(214,173,89,0.45);
    border-inline-start: 4px solid #D6AD59;
    border-radius: 12px;
}

[data-testid="stSidebar"] [data-testid="stAlert"] *,
[data-testid="stSidebar"] [data-testid="stAlertContainer"] * {
    color: #FFFFFF !important;
}

/* Sidebar buttons: gold, always readable */
[data-testid="stSidebar"] .stButton > button {
    background: #D6AD59 !important;
    color: #142D46 !important;
    border: 1px solid #E8C982 !important;
    border-radius: 12px;
    font-weight: 800;
    min-height: 45px;
    transition: all 0.25s ease;
}

[data-testid="stSidebar"] .stButton > button:hover {
    background: #F3E2B0 !important;
    color: #142D46 !important;
    border-color: #FFF3CC !important;
    transform: translateY(-2px);
    box-shadow: 0 6px 18px rgba(214,173,89,0.35);
}

[data-testid="stSidebar"] .stButton > button:active {
    background: #B8903C !important;
    color: #FFFFFF !important;
    transform: translateY(0);
    box-shadow: none;
}

[data-testid="stSidebar"] .stButton > button:focus:not(:active) {
    background: #D6AD59 !important;
    color: #142D46 !important;
    border-color: #E8C982 !important;
}

[data-testid="stSidebar"] .stButton > button:focus-visible {
    outline: 3px solid rgba(255,243,204,0.70) !important;
    outline-offset: 2px;
}

[data-testid="stSidebar"] .stButton > button p,
[data-testid="stSidebar"] .stButton > button span,
[data-testid="stSidebar"] .stButton > button div {
    color: inherit !important;
    font-weight: 800 !important;
}

/* ================= HERO ================= */

.hero {
    position: relative;
    overflow: hidden;
    border-radius: 24px;
    padding: 30px 36px 28px 36px;
    margin: 0 0 26px 0;
    background:
        radial-gradient(520px 260px at 92% 0%, rgba(57,198,192,0.22), transparent 70%),
        radial-gradient(420px 240px at 0% 100%, rgba(214,173,89,0.18), transparent 70%),
        linear-gradient(120deg, #112A42 0%, #1B4166 62%, #245A86 100%);
    box-shadow: 0 18px 40px rgba(17,42,66,0.22);
    border: 1px solid rgba(255,255,255,0.10);
    direction: __DIR__;
    text-align: start;
}

.hero::before {
    content: "{ }";
    position: absolute;
    right: 28px;
    top: -34px;
    font-family: ui-monospace, Menlo, Consolas, monospace;
    font-size: 170px;
    font-weight: 700;
    line-height: 1;
    color: rgba(255,255,255,0.055);
    pointer-events: none;
    direction: ltr;
}

.hero::after {
    content: "";
    position: absolute;
    left: 0; right: 0; bottom: 0;
    height: 3px;
    background: linear-gradient(90deg, #D6AD59, rgba(214,173,89,0));
}

.hero .chip {
    display: inline-block;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: .6px;
    color: #F0D99F;
    background: rgba(214,173,89,0.14);
    border: 1px solid rgba(214,173,89,0.45);
    padding: 4px 14px;
    border-radius: 999px;
    margin-bottom: 14px;
}

.hero .main-title {
    color: #FFFFFF;
    font-size: 38px;
    font-weight: 800;
    line-height: 1.25;
}

.hero .subtitle {
    color: #C8D8EA;
    font-size: 16px;
    margin-top: 4px;
}

.hero .welcome-card {
    margin-top: 20px;
    padding: 14px 18px;
    max-width: 760px;
    border-radius: 16px;
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.14);
    border-inline-start: 4px solid #D6AD59;
    color: #E3ECF6;
    font-size: 14px;
    line-height: 1.8;
}

.hero .welcome-card h3 {
    color: #FFFFFF;
    margin: 0 0 4px 0;
    padding: 0;
    font-size: 17px;
    font-weight: 800;
}

/* ================= DASHBOARD CARDS =================
   Each card is a real Streamlit container (key = card-<id>, or
   card-<id>-active when selected), so the button lives INSIDE the card
   and the selected state is a plain class on the card itself.          */

/* Let each card's wrapper grow so all four cards match the tallest one,
   whatever the font or screen width. */
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-card-"]) {
    flex: 1 1 auto;
}

[class*="st-key-card-"] {
    position: relative;
    box-sizing: border-box;
    padding: 22px 20px 18px 20px;
    border-radius: 20px;
    border: 3px solid #DFE7F1;
    background: linear-gradient(145deg, #FFFFFF, #F1F5FA);
    box-shadow: 0 8px 22px rgba(20,45,70,0.07);
    gap: 0.5rem;
    justify-content: space-between;
    transition: transform .25s ease, box-shadow .25s ease, border-color .25s ease;
}

[class*="st-key-card-"]:not([class*="-active"]):hover {
    transform: translateY(-3px);
    border-color: #BFCDDF;
    box-shadow: 0 14px 28px rgba(20,45,70,0.12);
}

.card-body {
    direction: __DIR__;
    text-align: start;
    margin-bottom: 6px;
}

.card-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 48px;
    height: 48px;
    font-size: 24px;
    border-radius: 14px;
    background: linear-gradient(135deg, #EEF4FB, #DCE8F6);
    border: 1px solid #D0DEEE;
}

.card-body h3 {
    margin: 12px 0 6px 0;
    padding: 0;
    font-size: 17px;
    font-weight: 800;
    color: #142D46;
}

.card-body p {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.7;
    color: #5E7188;
    min-height: 86px;   /* room for 4 lines, so every card has the same height */
}

/* Always rendered (empty when not selected) so card height never changes */
.badge-row {
    height: 28px;
    margin-bottom: 8px;
    display: flex;
    align-items: center;
}

.card-badge {
    display: inline-block;
    padding: 2px 11px;
    font-size: 11px;
    font-weight: 700;
    color: #142D46;
    border-radius: 999px;
    background: rgba(var(--glow, 20,45,70), 0.14);
    border: 1px solid rgba(var(--glow, 20,45,70), 0.45);
}

/* ----- Selected card: animated glowing ring, inner face unchanged -----
   The face is the padding-box layer (same gradient as every other card);
   the ring is a conic-gradient visible only through the 3px transparent
   border. A comet of the card's own colour travels around the ring.      */

[class*="st-key-card-"][class*="-active"] {
    border: 3px solid transparent;
    background:
        linear-gradient(145deg, #FFFFFF, #F1F5FA) padding-box,
        conic-gradient(
            from var(--glow-angle, 0deg),
            rgba(var(--glow), .28) 0deg,
            rgba(var(--glow), .28) 130deg,
            rgba(var(--glow), .85) 235deg,
            rgb(var(--glow-hi)) 300deg,
            rgba(var(--glow), .85) 335deg,
            rgba(var(--glow), .28) 360deg
        ) border-box;
    animation: glowSpin 2.8s linear infinite, glowPulse 2.8s ease-in-out infinite;
}

.st-key-card-academic-active    { --glow: 37,99,255;  --glow-hi: 140,180,255; }  /* Electric Blue */
.st-key-card-regulations-active { --glow: 224,170,40; --glow-hi: 255,226,140; }  /* Elegant Gold  */
.st-key-card-assistant-active   { --glow: 14,200,210; --glow-hi: 150,250,250; }  /* Turquoise     */
.st-key-card-settings-active    { --glow: 139,92,246; --glow-hi: 200,175,255; }  /* Violet        */

/* ================= BUTTONS INSIDE CARDS =================
   Every state sets BOTH background and text colour together, so white
   text can never land on a white background.                          */

[class*="st-key-card-"] .stButton,
[class*="st-key-card-"] .stButton > button {
    width: 100%;
}

[class*="st-key-card-"] .stButton > button {
    min-height: 44px;
    border-radius: 12px;
    background: #FFFFFF !important;
    color: #142D46 !important;
    border: 1.5px solid #C3D2E3 !important;
    font-weight: 800 !important;
    box-shadow: 0 2px 8px rgba(20,45,70,0.06);
    transition: background .2s ease, color .2s ease, border-color .2s ease, transform .2s ease, box-shadow .2s ease;
}

/* Hover: deep navy + white text + gold edge */
[class*="st-key-card-"] .stButton > button:hover {
    background: #142D46 !important;
    color: #FFFFFF !important;
    border-color: #D6AD59 !important;
    transform: translateY(-2px);
    box-shadow: 0 8px 18px rgba(20,45,70,0.22);
}

/* Pressed: darker navy + gold text */
[class*="st-key-card-"] .stButton > button:active {
    background: #0B1E30 !important;
    color: #F0D99F !important;
    border-color: #D6AD59 !important;
    transform: translateY(0);
    box-shadow: none;
}

/* Keyboard focus: clear gold ring (mouse focus keeps the normal look) */
[class*="st-key-card-"] .stButton > button:focus:not(:active):not(:hover) {
    background: #FFFFFF !important;
    color: #142D46 !important;
    border-color: #C3D2E3 !important;
}

[class*="st-key-card-"] .stButton > button:focus-visible {
    outline: 3px solid rgba(214,173,89,0.75) !important;
    outline-offset: 2px;
}

/* Text nodes always follow the button's colour */
[class*="st-key-card-"] .stButton > button p,
[class*="st-key-card-"] .stButton > button span,
[class*="st-key-card-"] .stButton > button div {
    color: inherit !important;
    font-weight: 800 !important;
}

/* ================= SECTION CONTENT ================= */

.section-card {
    background: #FFFFFF;
    border: 1px solid #DCE5EF;
    border-top: 4px solid rgb(var(--accent, 20,45,70));
    border-radius: 20px;
    padding: 26px 28px;
    margin: 22px 0 15px 0;
    box-shadow: 0 10px 28px rgba(20,45,70,0.08);
    direction: __DIR__;
    text-align: start;
    color: #193B59;
}

.section-card h2 {
    color: #142D46;
    font-weight: 800;
    padding: 0 0 6px 0;
}

.section-card p { color: #52667E; }

.section-card hr {
    border: 0;
    height: 1px;
    background: linear-gradient(90deg, rgba(var(--accent, 20,45,70),.55), transparent);
    margin: 14px 0;
}

.section-card b { color: #142D46; }

.sec-academic    { --accent: 37,99,255; }
.sec-regulations { --accent: 224,170,40; }
.sec-assistant   { --accent: 14,200,210; }
.sec-settings    { --accent: 139,92,246; }

/* ================= CHAT ================= */

.response-card {
    background: linear-gradient(135deg, #E8F7F4, #FFFFFF);
    border: 1px solid #9ADBCD;
    border-left: 5px solid #269B89;
    border-radius: 17px;
    padding: 20px;
    margin: 12px 0;
    color: #214D43;
    line-height: 1.9;
    direction: __DIR__;
    box-shadow: 0 5px 16px rgba(33,134,111,0.08);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

[data-testid="stChatMessage"] {
    border-radius: 16px;
    background: rgba(255,255,255,0.65);
    border: 1px solid rgba(20,45,70,0.07);
    color: #193B59;
    direction: __DIR__;
}

[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {
    color: #193B59;
}

[data-testid="stChatInput"] {
    border-radius: 15px;
}

[data-testid="stBottom"] > div { background: transparent; }

/* ================= FOOTER ================= */

.footer {
    text-align: center;
    color: #7A899D;
    font-size: 12px;
    line-height: 1.8;
    padding: 28px 5px;
    margin-top: 24px;
    /* soft backdrop keeps footer text clean over the background artwork */
    background: radial-gradient(ellipse 50% 50% at 50% 50%, rgba(246,248,251,0.96) 45%, rgba(246,248,251,0) 100%);
    border-top: 1px solid transparent;
    border-image: linear-gradient(90deg, transparent, rgba(214,173,89,.7), transparent) 1;
}

</style>
"""

st.markdown(
    CSS.replace("__BG_URL__", BG_URL).replace("__DIR__", direction),
    unsafe_allow_html=True
)


# ================= SIDEBAR =================
with st.sidebar:

    st.image("faculty_logo.png", width=130)

    st.markdown("""
    <div class="brand">
        <h2>Sinai AI</h2>
        <p>University Regulations Assistant</p>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.markdown(f"### {t['faculty']}")

    st.divider()

    st.selectbox(
        t["language"],
        ["English", "العربية"],
        key="language"
    )

    # Update language after selection
    t = LANG[st.session_state.language]

    st.markdown(f"### {t['version']}")

    regulation_options = {
        t["old_regulation"]: "old",
        t["new_regulation"]: "new"
    }
    selected_regulation = st.selectbox(
        " ",
        list(regulation_options.keys()),
        index=0 if st.session_state.regulation_type == "old" else 1,
        key="regulation_choice"
    )
    st.session_state.regulation_type = regulation_options[selected_regulation]

    st.info(t["available"])

    if st.button(t["new_chat"], use_container_width=True):
        st.session_state.messages = []
        st.session_state.active_section = "assistant"
        st.rerun()

    st.divider()
    st.caption("Sinai University | 2026")


# ================= HEADER =================
t = LANG[st.session_state.language]

st.markdown(f"""
<div class="hero">
<span class="chip">{t["faculty"]}</span>
<div class="main-title">{t["title"]}</div>
<div class="subtitle">{t["subtitle"]}</div>
<div class="welcome-card">
<h3>{t["welcome"]} 👋</h3>
{t["welcome_text"]}
</div>
</div>
""", unsafe_allow_html=True)


# ================= NAVIGATION =================
sections = [
    ("academic", t["academic"], "🎓", t["academic_desc"]),
    ("regulations", t["regulations"], "📚", t["reg_desc"]),
    ("assistant", t["assistant"], "🤖", t["chat_desc"]),
    ("settings", t["settings"], "⚙️", t["settings_desc"])
]

columns = st.columns(4, gap="medium")

for i, (section_id, label, emoji, desc) in enumerate(sections):

    with columns[i]:

        selected = st.session_state.active_section == section_id

        badge = (
            f'<span class="card-badge">{t["selected"]}</span>'
            if selected else ""
        )

        # The container key carries the selected state ("-active"), which is
        # what the CSS uses to draw the animated glowing ring on THIS card.
        card_key = f"card-{section_id}-active" if selected else f"card-{section_id}"

        with st.container(key=card_key):

            st.markdown(
                f"""
                <div class="card-body">
                    <span class="card-icon">{emoji}</span>
                    <h3>{label}</h3>
                    <p>{desc}</p>
                    <div class="badge-row">{badge}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

            if st.button(
                t["open"],
                key=f"nav_{section_id}",
                use_container_width=True
            ):
                st.session_state.active_section = section_id
                st.rerun()


# ================= SECTION CONTENT =================
active = st.session_state.active_section

if active == "academic":

    st.markdown(f"""
    <div class="section-card sec-academic">
        <h2>🎓 {t['academic']}</h2>
        <p>{t['academic_desc']}</p>
        <hr>
        <b>{t['faculty']}</b>
    </div>
    """, unsafe_allow_html=True)

elif active == "regulations":

    st.markdown(f"""
    <div class="section-card sec-regulations">
        <h2>📚 {t['regulations']}</h2>
        <p>{t['reg_desc']}</p>
        <hr>
        <b>{t['available']}</b>
    </div>
    """, unsafe_allow_html=True)

elif active == "settings":

    st.markdown(f"""
    <div class="section-card sec-settings">
        <h2>⚙️ {t['settings']}</h2>
        <p>{t['settings_desc']}</p>
        <hr>
        <b>{t['language']}: {st.session_state.language}</b>
    </div>
    """, unsafe_allow_html=True)

elif active == "assistant":

    st.markdown(f"""
    <div class="section-card sec-assistant">
        <h2>🤖 {t['chat_title']}</h2>
        <p>{t['chat_desc']}</p>
    </div>
    """, unsafe_allow_html=True)

    if not st.session_state.messages:
        st.info(t["empty"])

    # Display previous messages
    for message in st.session_state.messages:

        if message["role"] == "user":

            with st.chat_message("user"):
                st.markdown(message["content"])

        else:

            with st.chat_message("assistant"):

                safe_answer = html.escape(message["content"])

                st.markdown(
                    f'<div class="response-card">{safe_answer}</div>',
                    unsafe_allow_html=True
                )

    # Receive new question
    if prompt := st.chat_input(t["question"]):

        st.session_state.messages.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):

            with st.spinner(t["searching"]):

                ask = ask_direct if APP_MODE == "cloud" else ask_n8n
                answer, error = ask(prompt, st.session_state.regulation_type, t)

                if error:
                    answer = "⚠️ " + error

                safe_answer = html.escape(answer)

                st.markdown(
                    f'<div class="response-card">{safe_answer}</div>',
                    unsafe_allow_html=True
                )

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer
        })


# ================= FOOTER =================
st.markdown(f"""
<div class="footer">
    {t['footer']}
    <br>
    {t['powered']}
</div>
""", unsafe_allow_html=True)