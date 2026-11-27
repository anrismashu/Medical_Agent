import os
import shutil

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket
from pydantic import BaseModel, Field

from agent import (
    analyze_medical_image,
    medical_agent,
    text_to_speech_base64,
    transcribe_audio,
)
from ingest import ingest_pdf
from voice_agent import handle_voice_socket


app = FastAPI(title="Medical AI Agent Backend")
os.makedirs("./data", exist_ok=True)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    session_id: str = "default_session"
    voice_output: bool = False


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "Medical AI Agent"}


@app.websocket("/ws/voice")
async def live_voice_websocket(websocket: WebSocket):
    await handle_voice_socket(websocket)


@app.post("/chat")
def chat_endpoint(req: ChatRequest):
    config = {"configurable": {"thread_id": req.session_id}}
    result = medical_agent.invoke(
        {"query": req.query.strip()},
        config=config,
    )

    audio_b64 = None
    if req.voice_output:
        audio_b64 = text_to_speech_base64(result["response"])

    return {
        "answer": result["response"],
        "sources": result.get("sources", []),
        "audio_base64": audio_b64,
    }


@app.post("/chat-voice")
async def chat_voice_endpoint(
    audio: UploadFile = File(...),
    session_id: str = Form("default_session"),
):
    audio_bytes = await audio.read()

    transcribed_text = transcribe_audio(
        audio_bytes,
        audio.filename or "voice.webm",
    )

    if not transcribed_text.strip():
        raise HTTPException(
            status_code=422,
            detail="I could not hear speech in that recording. Please try again.",
        )

    config = {"configurable": {"thread_id": session_id}}
    result = medical_agent.invoke(
        {"query": transcribed_text},
        config=config,
    )

    return {
        "transcribed_query": transcribed_text,
        "answer": result["response"],
        "sources": result.get("sources", []),
        "audio_base64": text_to_speech_base64(result["response"]),
    }


@app.post("/chat-image")
async def chat_image_endpoint(
    image: UploadFile = File(...),
    prompt: str = Form("Describe visible features objectively. Do not diagnose."),
    session_id: str = Form("default_session"),
):
    if not (image.content_type or "").startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="Uploaded file must be an image.",
        )

    image_bytes = await image.read()
    vision_analysis = analyze_medical_image(image_bytes, prompt)

    combined_query = (
        f"User question: {prompt}\n\n"
        f"Visual observations from the image: {vision_analysis}"
    )

    config = {"configurable": {"thread_id": session_id}}
    result = medical_agent.invoke(
        {"query": combined_query},
        config=config,
    )

    return {
        "vision_summary": vision_analysis,
        "answer": result["response"],
        "sources": result.get("sources", []),
    }


@app.post("/upload")
async def upload_pdf_endpoint(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    filename = os.path.basename(file.filename)
    save_path = os.path.join("./data", filename)

    with open(save_path, "wb") as output:
        shutil.copyfileobj(file.file, output)

    chunks_added = ingest_pdf(save_path)

    return {
        "filename": filename,
        "chunks_indexed": chunks_added,
    }