"""MedGuide AI front end (Streamlit).

Run it: streamlit run app.py
Backend: python -m uvicorn backend:app --reload --port 8000

How this file is organised
  1. Settings and copy
  2. Page setup and styling
  3. Backend client
  4. Image helpers
  5. Session state and small helpers
  6. Actions
  7. Screen sections
  8. Entry point
"""

from __future__ import annotations

from live_voice import live_voice_console

import base64
import io
import os
import random
import re
import time
import uuid
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path

import requests
import streamlit as st
from PIL import Image, ImageFilter, ImageOps, ImageStat

from live_voice import live_voice_console
# ─────────────────────────────────────────────────────────────────────────────
# 1. Settings and copy
# ─────────────────────────────────────────────────────────────────────────────

API_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
START_COMMAND = "python -m uvicorn backend:app --reload --port 8000"

HEALTH_TIMEOUT = 70
REQUEST_TIMEOUT = 180

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MIN_SHORT_SIDE = 480
MIN_LONG_SIDE = 640
BLUR_THRESHOLD = 12

USER_AVATAR = ":material/person:"
BOT_AVATAR = ":material/health_and_safety:"

DISCLAIMER = (
    "Educational only. MedGuide does not diagnose, prescribe, "
    "or replace professional or emergency care."
)
DEFAULT_PHOTO_QUESTION = (
    "Describe visible features objectively and explain what questions "
    "I should ask a qualified clinician."
)
DEFAULT_CAMERA_QUESTION = "Describe visible features objectively. Do not diagnose."
EMPTY_ANSWER = "I couldn't put an answer together for that. Try rephrasing the question."

# Style name -> (what it means, hint added to the end of your question).
ANSWER_STYLES = {
    "Simple": (
        "Everyday words and short explanations.",
        "Explain in simple, plain language that a non-specialist can follow.",
    ),
    "Balanced": ("The standard answer.", ""),
    "Clinical": (
        "Precise terminology, with mechanisms where they help.",
        "Use precise clinical terminology and include mechanisms where relevant.",
    ),
}

STARTERS = {
    "Understand a condition": [
        "What is acromegaly?",
        "What is hypertension, and how is it measured?",
    ],
    "Know the signs": [
        "Explain diabetes symptoms",
        "What are common signs of anemia?",
    ],
    "Make sense of the jargon": [
        "What do benign and malignant mean?",
        "What does HbA1c measure?",
    ],
}

# (button label, message that is sent)
FOLLOW_UPS = [
    ("Explain it more simply", "Can you explain that again in simpler words?"),
    ("What should I ask my doctor?", "What questions should I ask my doctor about this?"),
    ("Summarize in three points", "Summarize that in three short bullet points."),
]

THINKING = [
    "Looking through your library…",
    "Reading the relevant sections…",
    "Putting the answer together…",
]


# ─────────────────────────────────────────────────────────────────────────────
# 2. Page setup and styling
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="MedGuide AI",
    page_icon=":material/health_and_safety:",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&display=swap');

:root { --mg-line: rgba(128, 128, 128, .28); }

.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp button {
    font-family: 'Figtree', system-ui, -apple-system, 'Segoe UI', sans-serif;
}

.block-container { max-width: 960px; padding-top: 1.4rem; padding-bottom: 5rem; }
footer { visibility: hidden; }

/* Greeting */
.mg-hero {
    background: #10312d;
    border-radius: 18px;
    padding: 1.7rem 1.9rem 1.6rem;
    margin-bottom: 1rem;
}
.mg-hero-title {
    color: #f4fbf8;
    font-size: 2.15rem;
    font-weight: 700;
    letter-spacing: -.02em;
    line-height: 1.15;
    margin-bottom: .55rem;
}
.mg-hero-text {
    color: #bfe0d7;
    font-size: 1.02rem;
    line-height: 1.55;
    max-width: 38rem;
}

/* Small bits */
.mg-label { font-size: .84rem; font-weight: 600; opacity: .7; margin: 1.2rem 0 .25rem; }
.mg-time  { font-size: .74rem; opacity: .55; margin-top: .2rem; }

/* Buttons and messages */
.stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 500; }
[data-testid="stChatMessage"] { border-radius: 14px; }

/* Starter prompts and follow-ups read like a list, so left-align them */
.st-key-starters .stButton > button,
.st-key-followups .stButton > button {
    justify-content: flex-start;
    text-align: left;
    height: auto;
    min-height: 2.6rem;
    padding: .5rem .8rem;
}
.st-key-starters .stButton > button p,
.st-key-followups .stButton > button p { text-align: left; }
</style>
"""


# ─────────────────────────────────────────────────────────────────────────────
# 3. Backend client
# ─────────────────────────────────────────────────────────────────────────────

@st.cache_data(ttl=10, show_spinner=False)
def check_backend() -> bool:
    """Cached for a few seconds so an offline backend doesn't slow every click."""
    try:
        requests.get(f"{API_URL}/health", timeout=HEALTH_TIMEOUT).raise_for_status()
        return True
    except requests.RequestException:
        return False


def post_to_backend(endpoint: str, **kwargs) -> tuple[dict | None, str | None]:
    """POST to the backend. Returns (data, None) or (None, friendly error)."""
    try:
        response = requests.post(
            f"{API_URL}{endpoint}",
            timeout=REQUEST_TIMEOUT,
            **kwargs,
        )
    except requests.Timeout:
        return None, (
            "That took longer than expected. Local models can be slow on the "
            "first question, so please try again."
        )
    except requests.RequestException:
        check_backend.clear()
        return None, (
            "I can't reach the backend right now. "
            f"Start it with `{START_COMMAND}` and try again."
        )

    try:
        data = response.json()
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}

    if not response.ok:
        detail = data.get("detail")
        if not isinstance(detail, str):
            detail = f"The backend returned an error ({response.status_code})."
        return None, detail

    return data, None


# ─────────────────────────────────────────────────────────────────────────────
# 4. Image helpers
# ─────────────────────────────────────────────────────────────────────────────

def prepare_image(raw: bytes) -> tuple[bytes | None, str]:
    """Check an image and return a cleaned JPEG, or (None, what to fix).

    This is a basic quality gate and does not judge medical content. The image
    is re-encoded, which also removes EXIF data such as GPS location.
    """
    if len(raw) > MAX_IMAGE_BYTES:
        return None, "That image is larger than 10 MB. Choose a smaller one."

    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except Exception:
        return None, "I couldn't read that file as an image. Try a JPG, PNG or WebP."

    image = ImageOps.exif_transpose(image)
    width, height = image.size

    if min(width, height) < MIN_SHORT_SIDE or max(width, height) < MIN_LONG_SIDE:
        return None, (
            f"That image is too small ({width} × {height}). "
            "Use a clear one that's at least 640 × 480 pixels."
        )

    edges = image.convert("L").filter(ImageFilter.FIND_EDGES)
    if ImageStat.Stat(edges).var[0] < BLUR_THRESHOLD:
        return None, (
            "That image looks a little blurry. Retake it in good light "
            "and keep the camera steady."
        )

    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=92, optimize=True)
    return buffer.getvalue(), "ok"


def make_thumbnail(jpeg: bytes, size: int = 480) -> bytes:
    image = Image.open(io.BytesIO(jpeg))
    image.thumbnail((size, size))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80)
    return buffer.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# 5. Session state and small helpers
# ─────────────────────────────────────────────────────────────────────────────

def init_state() -> None:
    st.session_state.setdefault("session_id", str(uuid.uuid4()))
    st.session_state.setdefault("messages", [])   # the conversation
    st.session_state.setdefault("library", [])    # PDFs indexed this session
    st.session_state.setdefault("upload_nonce", 0)  # bump to clear the uploader
    if "live_reply_id" not in st.session_state:
        st.session_state.live_reply_id = 0

    if "live_reply_audio" not in st.session_state:
        st.session_state.live_reply_audio = ""

    if "live_reply_error" not in st.session_state:
        st.session_state.live_reply_error = ""

    if "last_live_turn_id" not in st.session_state:
        st.session_state.last_live_turn_id = ""

    if "last_live_transcript" not in st.session_state:
        st.session_state.last_live_transcript = ""
    if "voice_mode" not in st.session_state:
        st.session_state.voice_mode = False


def new_conversation() -> None:
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.messages = []


def queue_prompt(prompt: str) -> None:
    """Button callback: ask this on the next run."""
    st.session_state.queued_prompt = prompt


def current_style() -> str:
    return st.session_state.get("style") or "Balanced"


def apply_style(question: str) -> str:
    hint = ANSWER_STYLES[current_style()][1]
    return f"{question}\n\n({hint})" if hint else question


def greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def clock() -> str:
    return datetime.now().strftime("%H:%M")


def word_stream(text: str, delay: float = 0.006):
    """Yield text piece by piece so a new answer appears as if being written."""
    for piece in re.split(r"(\s+)", text):
        if piece:
            yield piece
            time.sleep(delay)


def conversation_markdown() -> str:
    lines = [
        "# MedGuide AI conversation",
        "",
        f"Exported {datetime.now():%d %b %Y, %H:%M}",
        "",
    ]
    for msg in st.session_state.messages:
        speaker = "You" if msg["role"] == "user" else "MedGuide"
        lines += [f"### {speaker} ({msg['time']})", ""]
        if msg.get("image"):
            lines += ["_Photo attached._", ""]
        lines += [msg["content"], ""]
        if msg.get("sources"):
            lines += ["**Sources**", ""]
            lines += [f"{n}. {s}" for n, s in enumerate(msg["sources"], start=1)]
            lines.append("")
    lines += ["---", f"_{DISCLAIMER}_"]
    return "\n".join(lines)


def record_exchange(
    question: str,
    kind: str,
    data: dict,
    image: bytes | None = None,
) -> None:
    """Save one question and its answer to the conversation."""
    stamp = clock()
    st.session_state.messages.append(
        {
            "role": "user",
            "content": question,
            "kind": kind,  # "text", "image" or "voice"
            "time": stamp,
            "image": image,
            "sources": [],
            "audio": None,
        }
    )
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": data.get("answer") or EMPTY_ANSWER,
            "kind": "text",
            "time": stamp,
            "image": None,
            "sources": data.get("sources") or [],
            "audio": data.get("audio_base64"),
        }
    )
    st.session_state.animate_last = True


# ─────────────────────────────────────────────────────────────────────────────
# 6. Actions
# ─────────────────────────────────────────────────────────────────────────────

def show_offline_error() -> None:
    st.error(
        "The backend is offline, so I can't answer yet. "
        "Start it, then send your message again.",
        icon=":material/cloud_off:",
    )


def ask_text(question: str, online: bool) -> None:
    if not online:
        show_offline_error()
        return

    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)

    with st.chat_message("assistant", avatar=BOT_AVATAR):
        with st.spinner(random.choice(THINKING)):
            data, error = post_to_backend(
                "/chat",
                json={
                    "query": apply_style(question),
                    "session_id": st.session_state.session_id,
                    "voice_output": st.session_state.get("voice_output", False),
                },
            )
        if error:
            st.error(error)
            st.button(
                "Try again",
                icon=":material/refresh:",
                on_click=queue_prompt,
                args=(question,),
            )
            return

    record_exchange(question, "text", data)
    st.rerun()


def ask_photo(
    file_name: str,
    raw: bytes,
    question: str,
    *,
    inline: bool,
) -> None:
    """Send a photo. inline=True shows chat bubbles; False is for the camera dialog."""
    cleaned, problem = prepare_image(raw)
    if cleaned is None:
        st.error(problem, icon=":material/image_not_supported:")
        return

    thumbnail = make_thumbnail(cleaned)

    if inline:
        with st.chat_message("user", avatar=USER_AVATAR):
            st.image(thumbnail, width=240)
            st.markdown(question)

    bubble = st.chat_message("assistant", avatar=BOT_AVATAR) if inline else nullcontext()
    with bubble:
        with st.spinner("Looking at your photo and checking your library…"):
            data, error = post_to_backend(
                "/chat-image",
                files={"image": (f"{Path(file_name).stem}.jpg", cleaned, "image/jpeg")},
                data={
                    "prompt": apply_style(question),
                    "session_id": st.session_state.session_id,
                },
            )
        if error:
            st.error(error)
            return

    record_exchange(question, "image", data, image=thumbnail)
    st.rerun()


def ask_voice(audio) -> None:
    with st.chat_message("assistant", avatar=BOT_AVATAR):
        with st.spinner("Listening to your question…"):
            data, error = post_to_backend(
                "/chat-voice",
                files={"audio": (audio.name, audio.getvalue(), "audio/wav")},
                data={"session_id": st.session_state.session_id},
            )
        if error:
            st.error(error)
            return

    heard = data.get("transcribed_query") or "(voice question)"
    record_exchange(heard, "voice", data)
    st.rerun()


def index_pdfs(files) -> None:
    """Send each PDF to the backend, then reset the uploader and report back."""
    already = {item["name"] for item in st.session_state.library}
    to_index = [f for f in files if f.name not in already]
    notes = []

    skipped = [f.name for f in files if f.name in already]
    if skipped:
        notes.append(("warn", f"Already added in this session: {', '.join(skipped)}"))

    progress = st.progress(0.0, text="Getting started…")
    for number, pdf in enumerate(to_index, start=1):
        progress.progress(
            (number - 1) / len(to_index),
            text=f"Reading {pdf.name} ({number} of {len(to_index)})…",
        )
        data, error = post_to_backend(
            "/upload",
            files={"file": (pdf.name, pdf.getvalue(), "application/pdf")},
        )
        if error:
            notes.append(("warn", f"{pdf.name} wasn't added. {error}"))
            continue

        chunks = data.get("chunks_indexed", 0)
        st.session_state.library.append({"name": pdf.name, "chunks": chunks})
        notes.append(("ok", f"Added {pdf.name}: {chunks} sections indexed."))
    progress.empty()

    st.session_state.flash = notes
    st.session_state.upload_nonce += 1
    st.rerun()


def handle_submission(submission, online: bool) -> None:
    """Route whatever was sent from the message box."""
    text = (submission.text or "").strip()
    files = submission.files or []
    audio = getattr(submission, "audio", None)

    if not online:
        show_offline_error()
    elif audio:
        ask_voice(audio)
    elif files:
        if len(files) > 1:
            st.info("I can look at one photo at a time, so I'm using the first one.")
        photo = files[0]
        ask_photo(
            photo.name,
            photo.getvalue(),
            text or DEFAULT_PHOTO_QUESTION,
            inline=True,
        )
    elif text:
        ask_text(text, online)


# ─────────────────────────────────────────────────────────────────────────────
# 7. Screen sections
# ─────────────────────────────────────────────────────────────────────────────

@st.dialog("Take a photo", width="large")
def camera_dialog() -> None:
    st.caption(
        "One clear subject, bright light, steady focus. Keep names, addresses "
        "and other personal details out of the frame."
    )
    photo = st.camera_input("Camera", label_visibility="collapsed")
    question = st.text_input(
        "What would you like to know about it?",
        value=DEFAULT_CAMERA_QUESTION,
    )

    if st.button(
        "Analyze photo",
        icon=":material/visibility:",
        type="primary",
        disabled=photo is None,
        width="stretch",
    ):
        ask_photo(
            "camera_photo.jpg",
            photo.getvalue(),
            question.strip() or DEFAULT_CAMERA_QUESTION,
            inline=False,
        )


def render_library() -> None:
    st.markdown('<div class="mg-label">Your library</div>', unsafe_allow_html=True)

    for level, text in st.session_state.pop("flash", []):
        if level == "ok":
            st.toast(text, icon=":material/check_circle:")
        else:
            st.warning(text, icon=":material/warning:")

    count = len(st.session_state.library)
    st.caption(f"{count} PDF{'s' if count != 1 else ''} added in this session.")

    files = st.file_uploader(
        "Add medical PDFs",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"pdf_upload_{st.session_state.upload_nonce}",
    )

    if st.button(
        "Index PDFs",
        icon=":material/library_add:",
        disabled=not files or not check_backend(),
        width="stretch",
    ):
        index_pdfs(files)

    if st.session_state.library:
        with st.expander("What's been added", icon=":material/description:"):
            for item in st.session_state.library:
                st.caption(f"{item['name']}: {item['chunks']} sections")

def render_voice_mode(online: bool) -> None:
    left, right = st.columns([5, 1], vertical_alignment="center")

    with left:
        st.caption("MEDGUIDE · LIVE CONVERSATION")
        st.title("Talk with MedGuide", anchor=False)
        st.write(
            "Speak naturally, pause when you finish, and MedGuide will respond aloud. "
            "You can interrupt at any time."
        )

    with right:
        if st.button(
            "Exit",
            icon=":material/close:",
            width="stretch",
        ):
            st.session_state.voice_mode = False
            st.rerun()

    if not online:
        render_offline_notice()
        return

    st.warning(
        "For chest pain, severe breathing difficulty, stroke symptoms, severe "
        "bleeding, overdose, or immediate danger, contact local emergency services now.",
        icon=":material/emergency:",
    )

    live_voice_console(
        backend_url=API_URL,
        session_id=st.session_state.session_id,
    )

def render_sidebar(online: bool) -> None:
    with st.sidebar:
        st.title(":material/health_and_safety: MedGuide", anchor=False)
        st.caption("Evidence-led medical education")

        if online:
            st.success("Clinical service connected", icon=":material/check_circle:")
        else:
            st.error("Clinical service offline", icon=":material/error:")
            st.button(
                "Check again",
                icon=":material/refresh:",
                on_click=check_backend.clear,
                width="stretch",
            )

        st.markdown('<div class="mg-label">Conversation</div>', unsafe_allow_html=True)
        st.button(
            "New conversation",
            icon=":material/add_comment:",
            on_click=new_conversation,
            width="stretch",
        )
        st.download_button(
            "Export conversation",
            data=conversation_markdown(),
            file_name=f"medguide-{datetime.now():%Y%m%d-%H%M}.md",
            mime="text/markdown",
            icon=":material/download:",
            disabled=not st.session_state.messages,
            on_click="ignore",
            width="stretch",
        )

        st.markdown('<div class="mg-label">Answers</div>', unsafe_allow_html=True)
        st.segmented_control(
            "Answer style",
            list(ANSWER_STYLES),
            default="Balanced",
            key="style",
        )
        st.caption(ANSWER_STYLES[current_style()][0])
        st.toggle(
            "Read answers aloud",
            key="voice_output",
            help="Uses text-to-speech after an answer is generated.",
        )
        if st.button(
            "Live voice mode",
            icon=":material/mic:",
            type="primary",
            width="stretch",
        ):
            st.session_state.voice_mode = True
            st.session_state.live_reply_error = ""
            st.session_state.live_reply_audio = ""
            st.rerun()
        st.markdown('<div class="mg-label">Ask with a photo</div>', unsafe_allow_html=True)
        if st.button(
            "Take a photo",
            icon=":material/photo_camera:",
            disabled=not online,
            width="stretch",
        ):
            camera_dialog()
        st.caption("You can also attach a photo or record your voice in the message box.")

        render_library()

        st.divider()
        st.caption(DISCLAIMER)


def render_header() -> None:
    st.markdown(
        '<div class="mg-hero">'
        f'<div class="mg-hero-title">{greeting()}. What would you like to understand?</div>'
        '<div class="mg-hero-text">Ask in your own words, attach a clear photo, or record '
        "your voice. I'll look through the medical PDFs you've added and show you "
        "where each answer came from.</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def render_emergency_notice() -> None:
    st.warning(
        "**Emergency?** For chest pain, severe breathing difficulty, stroke symptoms, "
        "severe bleeding, overdose or immediate danger, contact local emergency "
        "services now. Don't wait for an answer here.",
        icon=":material/emergency:",
    )


def render_offline_notice() -> None:
    st.error(
        "I can't reach the clinical service yet. Start the backend, then ask again.",
        icon=":material/cloud_off:",
    )
    st.code(START_COMMAND, language="powershell")
    st.caption(f"Looking for it at {API_URL}")


def render_welcome(online: bool) -> None:
    st.subheader("Not sure where to start?", anchor=False)

    with st.container(key="starters"):
        columns = st.columns(len(STARTERS))
        for column, (group, prompts) in zip(columns, STARTERS.items()):
            with column:
                st.markdown(f"**{group}**")
                for prompt in prompts:
                    st.button(
                        prompt,
                        key=f"starter_{prompt}",
                        on_click=queue_prompt,
                        args=(prompt,),
                        disabled=not online,
                        width="stretch",
                    )

    with st.expander("Tips for photos and voice questions", icon=":material/tips_and_updates:"):
        st.markdown(
            "- **Photos:** one clear subject, bright light and steady focus, at least "
            "640 × 480 pixels and under 10 MB. Location data is removed before a photo is sent.\n"
            "- **Privacy:** keep names, addresses and ID numbers out of the frame.\n"
            "- **Voice:** tap the microphone in the message box, ask your question, then send."
        )


def render_sources(sources: list[str] | None) -> None:
    if not sources:
        return
    with st.expander(f"Where this came from ({len(sources)})", icon=":material/menu_book:"):
        for number, source in enumerate(sources, start=1):
            st.markdown(f"**[{number}]** {source}")


def render_audio(audio_b64: str | None) -> None:
    if not audio_b64:
        return
    try:
        st.audio(base64.b64decode(audio_b64), format="audio/mp3")
    except Exception:
        st.caption("The audio answer couldn't be played.")


def render_message(msg: dict, animate: bool = False) -> None:
    role = msg["role"]
    with st.chat_message(role, avatar=USER_AVATAR if role == "user" else BOT_AVATAR):
        if msg.get("kind") == "voice":
            st.caption(":material/mic: Asked by voice")
        elif msg.get("kind") == "image":
            st.caption(":material/image: Asked about a photo")

        if msg.get("image"):
            st.image(msg["image"], width=240)

        if animate and len(msg["content"]) <= 2500:
            st.write_stream(word_stream(msg["content"]))
        else:
            st.markdown(msg["content"])

        if role == "assistant":
            render_sources(msg.get("sources"))
            render_audio(msg.get("audio"))

        st.markdown(f'<div class="mg-time">{msg["time"]}</div>', unsafe_allow_html=True)


def render_history() -> None:
    messages = st.session_state.messages
    last = len(messages) - 1
    for index, msg in enumerate(messages):
        animate = (
            index == last
            and msg["role"] == "assistant"
            and st.session_state.pop("animate_last", False)
        )
        render_message(msg, animate=animate)


def render_followups() -> None:
    messages = st.session_state.messages
    if not messages or messages[-1]["role"] != "assistant":
        return

    with st.container(key="followups"):
        st.caption("Keep going")
        columns = st.columns(len(FOLLOW_UPS))
        for column, (label, prompt) in zip(columns, FOLLOW_UPS):
            column.button(
                label,
                key=f"followup_{len(messages)}_{label}",
                on_click=queue_prompt,
                args=(prompt,),
                width="stretch",
            )


# ─────────────────────────────────────────────────────────────────────────────
# 8. Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    init_state()
    st.markdown(CSS, unsafe_allow_html=True)

    online = check_backend()

    render_sidebar(online)

    if st.session_state.voice_mode:
        render_voice_mode(online)
        return

    render_header()
    render_emergency_notice()
    if not online:
        render_offline_notice()

    # The message box docks to the bottom of the page wherever it is called.
    # It is read first so the screen knows whether a question is on its way.
    submission = st.chat_input(
        "Ask about your medical library…",
        key="medical_chat",
        accept_file=True,
        file_type=["jpg", "jpeg", "png", "webp"],
        accept_audio=True,
        audio_sample_rate=16000,
        submit_mode="disable",
    )
    queued = st.session_state.pop("queued_prompt", None)
    busy = bool(submission or queued)

    if st.session_state.messages or busy:
        render_history()
    else:
        render_welcome(online)

    if not busy:
        render_followups()

    if queued:
        ask_text(queued, online)
    elif submission:
        handle_submission(submission, online)


main()