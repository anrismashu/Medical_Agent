from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path

import fitz


DATA_DIR = Path(__file__).resolve().parent / "data"
LIBRARY_FILE = DATA_DIR / "medical_library.json"
LOCK = threading.RLock()

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


def _read_library() -> list[dict]:
    if not LIBRARY_FILE.exists():
        return []

    try:
        with LIBRARY_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _write_library(chunks: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary = LIBRARY_FILE.with_suffix(".tmp")

    with temporary.open("w", encoding="utf-8") as file:
        json.dump(chunks, file, ensure_ascii=False)

    temporary.replace(LIBRARY_FILE)


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _split_text(text: str) -> list[str]:
    chunks: list[str] = []
    start = 0

    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))

        if end < len(text):
            pause = max(
                text.rfind(". ", start, end),
                text.rfind("; ", start, end),
                text.rfind(", ", start, end),
                text.rfind(" ", start, end),
            )
            if pause > start + 250:
                end = pause + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(end - CHUNK_OVERLAP, start + 1)

    return chunks


def ingest_pdf(pdf_path: str) -> int:
    """Extract PDF text into a lightweight local JSON library."""

    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    source_name = os.path.basename(path.name)
    new_chunks: list[dict] = []

    document = fitz.open(path)

    try:
        for page_index, page in enumerate(document):
            text = _clean_text(page.get_text("text"))

            if not text:
                continue

            for chunk_index, chunk in enumerate(_split_text(text)):
                new_chunks.append(
                    {
                        "id": f"{source_name}-{page_index + 1}-{chunk_index}",
                        "source_file": source_name,
                        "page_number": page_index + 1,
                        "text": chunk,
                    }
                )
    finally:
        document.close()

    if not new_chunks:
        raise ValueError("No readable text was found in this PDF.")

    with LOCK:
        existing = [
            item
            for item in _read_library()
            if item.get("source_file") != source_name
        ]
        _write_library(existing + new_chunks)

    return len(new_chunks)


def _tokens(text: str) -> set[str]:
    ignored = {
        "about", "after", "again", "also", "and", "are", "can", "for",
        "from", "how", "into", "is", "its", "like", "more", "of", "on",
        "or", "please", "the", "their", "this", "to", "what", "when",
        "which", "with", "would", "you", "your",
    }

    return {
        token
        for token in re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
        if token not in ignored
    }


def search_library(query: str, limit: int = 4) -> list[dict]:
    """Small, fast keyword retrieval that fits Render Free memory."""

    query_tokens = _tokens(query)

    if not query_tokens:
        return []

    with LOCK:
        library = _read_library()

    ranked: list[tuple[int, dict]] = []

    for item in library:
        text = item.get("text", "").lower()
        score = sum(text.count(token) for token in query_tokens)

        if " ".join(query_tokens) in text:
            score += 3

        if score > 0:
            ranked.append((score, item))

    ranked.sort(
        key=lambda pair: (
            pair[0],
            pair[1].get("page_number", 0),
        ),
        reverse=True,
    )

    return [item for _, item in ranked[:limit]]


def library_chunk_count() -> int:
    with LOCK:
        return len(_read_library())


if __name__ == "__main__":
    sample = "./data/medical_book.pdf"

    if os.path.exists(sample):
        count = ingest_pdf(sample)
        print(f"Indexed {count} lightweight text chunks.")
    else:
        print("Place a PDF in ./data or upload one through MedGuide.")