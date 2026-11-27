from __future__ import annotations

import asyncio
import base64
import json
import re
import uuid

from fastapi import WebSocket, WebSocketDisconnect

from agent import medical_agent, text_to_speech_base64, transcribe_audio


MIN_AUDIO_BYTES = 1_500
MAX_AUDIO_BYTES = 6 * 1024 * 1024

GREETING = (
    "Hi, I am MedGuide. I can explain health topics using your medical library. "
    "What would you like to talk about?"
)


def split_for_speech(text: str, limit: int = 180) -> list[str]:
    """Create short natural pieces so the browser can begin speaking early."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)

    parts: list[str] = []

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        while len(sentence) > limit:
            cut = max(
                sentence.rfind(", ", 0, limit),
                sentence.rfind("; ", 0, limit),
                sentence.rfind(" ", 0, limit),
            )

            if cut < 40:
                cut = limit

            parts.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()

        if sentence:
            parts.append(sentence)

    return parts or ["Sorry, I could not create a spoken answer."]


class VoiceSession:
    def __init__(self, websocket: WebSocket, session_id: str):
        self.websocket = websocket
        self.session_id = session_id
        self.current_task: asyncio.Task | None = None
        self.send_lock = asyncio.Lock()

    async def send(self, payload: dict) -> None:
        async with self.send_lock:
            await self.websocket.send_json(payload)

    def cancel_current_turn(self) -> None:
        if self.current_task and not self.current_task.done():
            self.current_task.cancel()

    def start_turn(self, turn: int, audio_b64: str) -> None:
        self.cancel_current_turn()
        self.current_task = asyncio.create_task(
            self.process_turn(turn, audio_b64)
        )

    async def say(self, turn: int, text: str, sequence: int) -> None:
        audio_b64 = await asyncio.to_thread(text_to_speech_base64, text)

        await self.send(
            {
                "type": "sentence",
                "turn": turn,
                "seq": sequence,
                "text": text,
                "audio": audio_b64,
                "mime": "audio/mpeg",
            }
        )

    async def greet(self) -> None:
        await self.say(0, GREETING, 0)
        await self.send({"type": "done", "turn": 0})

    async def process_turn(self, turn: int, audio_b64: str) -> None:
        try:
            await self.send(
                {
                    "type": "state",
                    "turn": turn,
                    "state": "thinking",
                }
            )

            try:
                audio_bytes = base64.b64decode(audio_b64, validate=True)
            except Exception:
                await self.send(
                    {
                        "type": "error",
                        "turn": turn,
                        "message": "I could not read that voice recording.",
                    }
                )
                return

            if not MIN_AUDIO_BYTES <= len(audio_bytes) <= MAX_AUDIO_BYTES:
                await self.send({"type": "no_speech", "turn": turn})
                return

            question = await asyncio.to_thread(
                transcribe_audio,
                audio_bytes,
                "live-voice.webm",
            )

            question = (question or "").strip()

            if not question:
                await self.send({"type": "no_speech", "turn": turn})
                return

            await self.send(
                {
                    "type": "user_text",
                    "turn": turn,
                    "text": question,
                }
            )

            spoken_question = (
                f"{question}\n\n"
                "Reply as a warm medical education voice assistant. "
                "Use plain spoken language, keep the answer concise, do not use "
                "markdown, and do not diagnose the person."
            )

            config = {
                "configurable": {
                    "thread_id": self.session_id,
                }
            }

            result = await asyncio.to_thread(
                medical_agent.invoke,
                {"query": spoken_question},
                config=config,
            )

            answer = (result.get("response") or "").strip()

            if not answer:
                answer = "Sorry, I could not prepare an answer. Please try again."

            chunks = split_for_speech(answer)

            for sequence, chunk in enumerate(chunks):
                await self.say(turn, chunk, sequence)

            await self.send(
                {
                    "type": "done",
                    "turn": turn,
                    "sources": result.get("sources", []),
                }
            )

        except asyncio.CancelledError:
            # The person started talking again, so stop the old answer.
            raise

        except Exception:
            await self.send(
                {
                    "type": "error",
                    "turn": turn,
                    "message": "I could not complete that voice response. Please try again.",
                }
            )


async def handle_voice_socket(websocket: WebSocket) -> None:
    await websocket.accept()

    session_id = websocket.query_params.get("session_id") or str(uuid.uuid4())
    session = VoiceSession(websocket, session_id)

    try:
        while True:
            raw_message = await websocket.receive_text()

            try:
                message = json.loads(raw_message)
            except json.JSONDecodeError:
                continue

            message_type = message.get("type")

            if message_type == "start":
                await session.send({"type": "ready"})

                if message.get("greeting", True):
                    session.current_task = asyncio.create_task(session.greet())

            elif message_type == "utterance":
                try:
                    turn = int(message.get("turn", 1))
                except (TypeError, ValueError):
                    turn = 1

                session.start_turn(turn, message.get("audio", ""))

            elif message_type == "interrupt":
                session.cancel_current_turn()

    except WebSocketDisconnect:
        pass

    finally:
        session.cancel_current_turn()