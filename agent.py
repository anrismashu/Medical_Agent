from __future__ import annotations

import base64
import io
import os
from functools import lru_cache
from typing import List, TypedDict

from dotenv import load_dotenv
from groq import Groq
from gtts import gTTS
from langchain_community.tools import DuckDuckGoSearchResults
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from ingest import get_vectorstore

load_dotenv()


class AgentState(TypedDict, total=False):
    query: str
    urgent: bool
    intent: str
    kb_context: str
    sources: List[str]
    needs_web_search: bool
    web_context: str
    response: str


RED_FLAG_PHRASES = [
    "chest pain",
    "cannot breathe",
    "trouble breathing",
    "difficulty breathing",
    "face drooping",
    "slurred speech",
    "one sided weakness",
    "suicide",
    "kill myself",
    "overdose",
    "poisoning",
    "uncontrolled bleeding",
]


@lru_cache(maxsize=1)
def get_llm() -> ChatGroq | None:
    """Create the Groq LangChain model only when configured."""

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model_name = os.getenv("GROQ_MODEL", "").strip()

    if not api_key or not model_name:
        return None

    return ChatGroq(
        model=model_name,
        temperature=0.2,
        groq_api_key=api_key,
    )


@lru_cache(maxsize=1)
def get_groq_client() -> Groq | None:
    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key:
        return None

    return Groq(api_key=api_key)


@lru_cache(maxsize=1)
def get_web_search_tool() -> DuckDuckGoSearchResults:
    return DuckDuckGoSearchResults(num_results=3)


def emergency_response(_: AgentState) -> dict:
    return {
        "response": (
            "Your message may describe an emergency. Please contact your local "
            "emergency number or go to the nearest emergency department now. "
            "Do not wait for an online chatbot response. "
            "If you may harm yourself, contact emergency services or a local crisis line "
            "and stay with someone you trust."
        ),
        "sources": [],
    }


def triage_query(state: AgentState) -> dict:
    query = state["query"].lower()
    urgent = any(phrase in query for phrase in RED_FLAG_PHRASES)
    return {"urgent": urgent}


def route_after_triage(state: AgentState) -> str:
    return "urgent" if state.get("urgent") else "continue"


def understand_query(state: AgentState) -> dict:
    llm = get_llm()

    if llm is None:
        return {"intent": state["query"]}

    prompt = (
        "Summarize this medical question and its main medical concepts in one sentence. "
        "Do not diagnose.\n\n"
        f"Question: {state['query']}"
    )

    try:
        result = llm.invoke([HumanMessage(content=prompt)])
        return {"intent": str(result.content).strip()}
    except Exception:
        return {"intent": state["query"]}


def retrieve_from_kb(state: AgentState) -> dict:
    try:
        vectorstore = get_vectorstore()
        documents = vectorstore.similarity_search(state["query"], k=4)
    except Exception:
        documents = []

    if not documents:
        return {
            "kb_context": "",
            "sources": [],
        }

    context_parts = []
    sources = []

    for document in documents:
        page_number = document.metadata.get("page_number", "N/A")
        source_file = document.metadata.get("source_file", "Medical Knowledge Base")

        context_parts.append(
            f"[{source_file} — Page {page_number}]\n{document.page_content}"
        )

        citation = f"{source_file} (Page {page_number})"
        if citation not in sources:
            sources.append(citation)

    return {
        "kb_context": "\n\n".join(context_parts),
        "sources": sources,
    }


def decide_search(state: AgentState) -> dict:
    """Use web search only if enabled and the PDF has no useful context."""

    web_search_enabled = (
        os.getenv("ENABLE_WEB_SEARCH", "false").strip().lower() == "true"
    )

    if not web_search_enabled:
        return {"needs_web_search": False}

    if not state.get("kb_context"):
        return {"needs_web_search": True}

    return {"needs_web_search": False}


def route_after_search_decision(state: AgentState) -> str:
    return "web_search" if state.get("needs_web_search") else "generate"


def run_web_search(state: AgentState) -> dict:
    try:
        search_tool = get_web_search_tool()
        results = search_tool.invoke(
            f"reliable medical information {state['query']}"
        )

        updated_sources = state.get("sources", []) + [
            "DuckDuckGo web search results"
        ]

        return {
            "web_context": str(results),
            "sources": updated_sources,
        }

    except Exception as error:
        return {
            "web_context": f"Web search unavailable: {error}",
        }


def local_evidence_fallback(state: AgentState) -> str:
    context = state.get("kb_context", "")

    if not context:
        return (
            "No matching information was found in the local medical library yet. "
            "Upload a reliable and current medical PDF, or consult a qualified clinician "
            "for personal medical advice."
        )

    return (
        "The language model is not configured, so here are the most relevant "
        "passages from your local medical library:\n\n"
        f"{context[:3500]}\n\n"
        "Educational information only — not a diagnosis. Seek professional care "
        "for personal medical advice."
    )


def generate_response(state: AgentState) -> dict:
    llm = get_llm()

    if llm is None:
        return {"response": local_evidence_fallback(state)}

    system_prompt = """
You are a careful medical education assistant.

Rules:
- Use the supplied PDF knowledge-base context first.
- Never diagnose an individual or prescribe treatment or medication doses.
- If the sources are insufficient, say so clearly.
- Structure answers clearly with headings or bullet points.
- Cite supplied PDF sources when relevant.
- End every answer with exactly:
  Educational information only — not a diagnosis. Seek professional care for personal medical advice.
"""

    user_prompt = f"""
User question:
{state["query"]}

Interpreted intent:
{state.get("intent", "")}

Local PDF knowledge-base context:
{state.get("kb_context", "No relevant local PDF context found.")}

Optional web context:
{state.get("web_context", "No web search used.")}
"""

    try:
        result = llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )

        response = str(result.content).strip()

        if "Educational information only" not in response:
            response += (
                "\n\nEducational information only — not a diagnosis. "
                "Seek professional care for personal medical advice."
            )

        return {"response": response}

    except Exception as error:
        return {
            "response": (
                f"{local_evidence_fallback(state)}\n\n"
                f"LLM connection issue: {error}"
            )
        }


workflow = StateGraph(AgentState)

workflow.add_node("triage", triage_query)
workflow.add_node("urgent", emergency_response)
workflow.add_node("understand", understand_query)
workflow.add_node("retrieve", retrieve_from_kb)
workflow.add_node("decide", decide_search)
workflow.add_node("web_search", run_web_search)
workflow.add_node("generate", generate_response)

workflow.set_entry_point("triage")

workflow.add_conditional_edges(
    "triage",
    route_after_triage,
    {
        "urgent": "urgent",
        "continue": "understand",
    },
)

workflow.add_edge("urgent", END)
workflow.add_edge("understand", "retrieve")
workflow.add_edge("retrieve", "decide")

workflow.add_conditional_edges(
    "decide",
    route_after_search_decision,
    {
        "web_search": "web_search",
        "generate": "generate",
    },
)

workflow.add_edge("web_search", "generate")
workflow.add_edge("generate", END)

memory = MemorySaver()
medical_agent = workflow.compile(checkpointer=memory)


def transcribe_audio(audio_bytes: bytes, filename: str = "voice.wav") -> str:
    client = get_groq_client()

    if client is None:
        raise RuntimeError("Add GROQ_API_KEY to .env before using voice input.")

    model_name = os.getenv(
        "GROQ_TRANSCRIPTION_MODEL",
        "whisper-large-v3-turbo",
    )

    transcription = client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=model_name,
        temperature=0,
    )

    return transcription.text


def text_to_speech_base64(text: str) -> str:
    clean_text = text.replace("*", "").replace("#", "")[:1200]

    speech = gTTS(text=clean_text, lang="en")
    buffer = io.BytesIO()
    speech.write_to_fp(buffer)
    buffer.seek(0)

    return base64.b64encode(buffer.read()).decode("utf-8")


def analyze_medical_image(image_bytes: bytes, prompt: str) -> str:
    client = get_groq_client()
    vision_model = os.getenv("GROQ_VISION_MODEL", "").strip()

    if client is None or not vision_model:
        return (
            "Image analysis is not configured. Add GROQ_API_KEY and GROQ_VISION_MODEL "
            "to your .env file. Images cannot confirm or rule out a medical diagnosis."
        )

    image_base64 = base64.b64encode(image_bytes).decode("utf-8")

    completion = client.chat.completions.create(
        model=vision_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"Describe visible features in this image in response to: {prompt}. "
                            "Do not diagnose. State that clinical assessment is required."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        },
                    },
                ],
            }
        ],
    )

    return completion.choices[0].message.content