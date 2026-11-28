from __future__ import annotations

import base64
import io
import os
import re
from collections import defaultdict, deque
from functools import lru_cache

from dotenv import load_dotenv
from groq import Groq
from gtts import gTTS

from ingest import search_library


load_dotenv()


class FeatureNotConfigured(RuntimeError):
    pass


RED_FLAG_PHRASES = (
    "chest pain",
    "trouble breathing",
    "difficulty breathing",
    "cannot breathe",
    "signs of stroke",
    "face drooping",
    "severe bleeding",
    "overdose",
    "suicidal",
    "kill myself",
)

FOLLOW_UP_WORDS = re.compile(
    r"\b(it|that|those|them|more|why|how|what about)\b",
    re.IGNORECASE,
)


def get_groq_client() -> Groq | None:
    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key:
        return None

    return Groq(api_key=api_key)


def _require_groq() -> Groq:
    client = get_groq_client()

    if client is None:
        raise FeatureNotConfigured(
            "GROQ_API_KEY is not configured on the backend."
        )

    return client


def emergency_response(_: dict | None = None) -> dict:
    return {
        "response": (
            "Your message may describe an emergency. Please contact your local "
            "emergency number or go to the nearest emergency department now. "
            "Do not wait for an online chatbot response."
        ),
        "sources": [],
    }


def _looks_like_personal_emergency(query: str) -> bool:
    lowered = query.lower()

    personal_markers = (
        "i have",
        "i am having",
        "i'm having",
        "my chest",
        "my face",
        "my breathing",
        "help me",
        "happening to me",
    )

    return (
        any(phrase in lowered for phrase in RED_FLAG_PHRASES)
        and any(marker in lowered for marker in personal_markers)
    )


def _format_context(documents: list[dict]) -> tuple[str, list[str]]:
    passages: list[str] = []
    sources: list[str] = []

    for index, document in enumerate(documents, start=1):
        source = document.get("source_file", "Medical library")
        page = document.get("page_number", "N/A")
        text = document.get("text", "")

        passages.append(f"[{index}] {source}, page {page}\n{text}")

        citation = f"{source} (Page {page})"
        if citation not in sources:
            sources.append(citation)

    return "\n\n".join(passages), sources


def _medical_system_prompt() -> str:
    return """
You are MedGuide, an evidence-led medical education assistant.

Rules:
- Give educational information, not a personal diagnosis.
- Do not prescribe medicines, doses, or treatment plans.
- Use short headings and bullet points when useful.
- If local PDF passages are supplied, ground the response in them.
- Cite local passages using [1], [2], and so on when they are used.
- If there are no relevant local passages, say that clearly and provide cautious,
  general medical education.
- For urgent symptoms, tell the person to contact emergency services.
- End every answer with: "Educational information only — not a diagnosis. Seek
  professional care for personal medical advice."
""".strip()


class LightweightMedicalAgent:
    """Keeps the old medical_agent.invoke(...) interface without LangGraph."""

    def __init__(self) -> None:
        self.history: dict[str, deque[tuple[str, str]]] = defaultdict(
            lambda: deque(maxlen=4)
        )

    def invoke(self, state: dict, config: dict | None = None) -> dict:
        query = str(state.get("query", "")).strip()

        if not query:
            return {
                "response": "Please enter a medical question.",
                "sources": [],
            }

        if _looks_like_personal_emergency(query):
            return emergency_response()

        thread_id = "default_session"

        if config:
            thread_id = (
                config.get("configurable", {}).get("thread_id")
                or thread_id
            )

        documents = search_library(query, limit=4)
        context, sources = _format_context(documents)

        recent_turns = self.history[thread_id]
        history_text = "\n".join(
            f"User: {old_query}\nMedGuide: {old_answer[:500]}"
            for old_query, old_answer in recent_turns
        )

        user_message = f"""
Question:
{query}

Relevant local medical-library passages:
{context if context else "No relevant local PDF passages were found."}

Recent conversation:
{history_text if history_text else "No previous conversation."}
""".strip()

        try:
            client = _require_groq()

            response = client.chat.completions.create(
                model=os.getenv(
                    "GROQ_MODEL",
                    "openai/gpt-oss-20b",
                ),
                temperature=0.2,
                max_tokens=900,
                messages=[
                    {
                        "role": "system",
                        "content": _medical_system_prompt(),
                    },
                    {
                        "role": "user",
                        "content": user_message,
                    },
                ],
            )

            answer = (
                response.choices[0].message.content
                or "I could not prepare an answer."
            ).strip()

        except FeatureNotConfigured as error:
            answer = (
                f"{error} Add the key in Render Environment settings, then "
                "redeploy the backend."
            )

        except Exception as error:
            raise RuntimeError(
                f"Groq could not generate the answer: {error}"
            ) from error

        recent_turns.append((query, answer))

        return {
            "response": answer,
            "sources": sources,
        }


medical_agent = LightweightMedicalAgent()


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "voice.webm",
) -> str:
    client = _require_groq()

    transcription = client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=os.getenv(
            "GROQ_TRANSCRIPTION_MODEL",
            "whisper-large-v3-turbo",
        ),
        temperature=0,
    )

    return str(transcription.text).strip()


def text_to_speech_base64(text: str) -> str:
    """Free speech output. Returns an empty string if TTS is unavailable."""

    clean_text = re.sub(r"[*#`_]", "", text)
    clean_text = clean_text[:1800].strip()

    if not clean_text:
        return ""

    try:
        buffer = io.BytesIO()

        gTTS(
            text=clean_text,
            lang=os.getenv("GTTS_LANG", "en"),
        ).write_to_fp(buffer)

        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    except Exception:
        return ""


def analyze_medical_image(image_bytes: bytes, prompt: str) -> str:
    client = _require_groq()

    vision_model = os.getenv(
        "GROQ_VISION_MODEL",
        "qwen/qwen3.8-27b",
    ).strip()

    encoded_image = base64.b64encode(image_bytes).decode("utf-8")

    response = client.chat.completions.create(
        model=vision_model,
        temperature=0.1,
        max_tokens=700,
        messages=[
            {
                "role": "system",
                "content": (
                    "You describe images for medical education. Describe only "
                    "visible features objectively. Do not diagnose a person, "
                    "identify a person, or claim certainty from an image. "
                    "If image quality is poor, clearly say so."
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"User request: {prompt}\n\n"
                            "Give a concise objective image description and "
                            "include a brief educational disclaimer."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": (
                                "data:image/jpeg;base64,"
                                f"{encoded_image}"
                            )
                        },
                    },
                ],
            },
        ],
    )

    return (
        response.choices[0].message.content
        or "I could not analyze that image."
    ).strip()