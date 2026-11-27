from __future__ import annotations

import base64
import hashlib
import uuid

import requests
import streamlit as st


API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="MedGuide Voice",
    page_icon=":material/mic:",
    layout="centered",
)


def backend_online() -> bool:
    try:
        response = requests.get(f"{API_URL}/health", timeout=3)
        response.raise_for_status()
        return True
    except requests.RequestException:
        return False


def ask_voice_agent(audio_file) -> tuple[dict | None, str | None]:
    try:
        response = requests.post(
            f"{API_URL}/chat-voice",
            files={
                "audio": (
                    "voice-question.wav",
                    audio_file.getvalue(),
                    "audio/wav",
                )
            },
            data={"session_id": st.session_state.voice_session_id},
            timeout=180,
        )

        data = response.json()

        if not response.ok:
            return None, data.get("detail", "Voice request failed.")

        return data, None

    except requests.RequestException:
        return None, "Cannot reach the MedGuide backend. Start Uvicorn first."


if "voice_session_id" not in st.session_state:
    st.session_state.voice_session_id = str(uuid.uuid4())

if "voice_turn" not in st.session_state:
    st.session_state.voice_turn = 1

if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = ""

if "voice_result" not in st.session_state:
    st.session_state.voice_result = None


connected = backend_online()

with st.container(border=True):
    st.caption("MEDGUIDE · VOICE CONVERSATION")
    st.title("Voice mode", anchor=False)
    st.write(
        "Speak naturally. MedGuide will transcribe your question, search your "
        "medical library, and answer aloud."
    )

    if connected:
        st.success(
            "Voice agent ready. Microphone permission is requested only after you record.",
            icon=":material/check_circle:",
        )
    else:
        st.error(
            "Backend is offline. Keep Uvicorn running before using voice mode.",
            icon=":material/error:",
        )


if not connected:
    st.code(
        "python -m uvicorn backend:app --reload --port 8000",
        language="powershell",
    )
    st.stop()


st.warning(
    "For chest pain, severe breathing difficulty, stroke symptoms, overdose, "
    "severe bleeding, or immediate danger, contact local emergency services now.",
    icon=":material/emergency:",
)


recording = st.audio_input(
    "Start speaking",
    sample_rate=16000,
    key=f"voice_input_{st.session_state.voice_turn}",
)


if recording:
    audio_bytes = recording.getvalue()
    audio_hash = hashlib.sha256(audio_bytes).hexdigest()

    if audio_hash != st.session_state.last_audio_hash:
        st.session_state.last_audio_hash = audio_hash

        with st.spinner("MedGuide is listening, searching sources, and preparing a voice reply…"):
            result, error = ask_voice_agent(recording)

        if error:
            st.error(error)
        else:
            st.session_state.voice_result = result
            st.rerun()


if st.session_state.voice_result:
    result = st.session_state.voice_result
    audio_base64 = result.get("audio_base64")

    with st.container(border=True):
        st.subheader("MedGuide response", anchor=False)

        if audio_base64:
            st.audio(
                base64.b64decode(audio_base64),
                format="audio/mp3",
                autoplay=True,
                alt="Spoken MedGuide response",
            )
            st.caption("If playback does not start automatically, press the play button.")
        else:
            st.error("The agent created no voice response.")

        with st.expander("Show transcript and sources"):
            st.markdown(f"**You said:** {result['transcribed_query']}")
            st.markdown(result["answer"])

            if result.get("sources"):
                st.markdown("**Evidence used:**")
                for source in result["sources"]:
                    st.markdown(f"- {source}")

    if st.button(
        "Ask another voice question",
        icon=":material/mic:",
        type="primary",
        width="stretch",
    ):
        st.session_state.voice_turn += 1
        st.session_state.last_audio_hash = ""
        st.session_state.voice_result = None
        st.rerun()