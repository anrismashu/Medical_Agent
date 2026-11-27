from __future__ import annotations

import hashlib
import os
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter


CHROMA_DIR = "./chroma_db"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION_NAME = "medical_kb"


@lru_cache(maxsize=1)
def get_embeddings() -> HuggingFaceEmbeddings:
    """Load the free embedding model once, not on every request."""
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def get_vectorstore() -> Chroma:
    """Open the persistent local Chroma database."""
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )


def ingest_pdf(pdf_path: str) -> int:
    """Read a PDF, split it into chunks, and save embeddings locally."""

    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    source_file = os.path.basename(pdf_path)

    # 1. Load PDF pages with metadata.
    loader = PyMuPDFLoader(pdf_path)
    documents = loader.load()

    # 2. Split each page into overlapping chunks.
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
    )
    chunks = splitter.split_documents(documents)

    # 3. Add clean citation metadata.
    for chunk in chunks:
        chunk.metadata["page_number"] = chunk.metadata.get("page", 0) + 1
        chunk.metadata["source_file"] = source_file

    vectorstore = get_vectorstore()

    # Remove the prior indexed copy of this filename, if it exists.
    try:
        vectorstore.delete(where={"source_file": source_file})
    except Exception:
        pass

    # Stable IDs avoid duplicate chunks if you index the same PDF again.
    chunk_ids = [
        hashlib.sha256(
            f"{source_file}|{chunk.metadata['page_number']}|{chunk.page_content}".encode(
                "utf-8"
            )
        ).hexdigest()
        for chunk in chunks
    ]

    # 4. Create local embeddings and save them in ChromaDB.
    vectorstore.add_documents(documents=chunks, ids=chunk_ids)

    return len(chunks)


if __name__ == "__main__":
    sample_pdf = "./data/medical_book.pdf"

    if os.path.exists(sample_pdf):
        count = ingest_pdf(sample_pdf)
        print(f"Successfully indexed {count} chunks into ChromaDB.")
    else:
        print("Place a PDF at ./data/medical_book.pdf first.")