import os
import hashlib
from typing import Dict, Any, List, Optional
from langchain_text_splitters import RecursiveCharacterTextSplitter
import chromadb

from app.core.config import get_settings
from app.services.parsers import parse_document_pages, parse_pdf
from app.services.vectorstore import upsert_chunks


def generate_document_id(file_path: str) -> str:
    """
    Generates a deterministic document ID based on filename and size hash.
    """
    filename = os.path.basename(file_path)
    file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
    content_key = f"{filename}_{file_size}".encode("utf-8")
    return hashlib.sha256(content_key).hexdigest()[:16]


def extract_text_from_pdf(file_path: str) -> str:
    """
    Backwards-compatible wrapper for PDF text extraction.
    """
    return parse_pdf(file_path)


def split_text_into_chunks(
    text: str,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None
) -> List[str]:
    """
    Splits text into chunks using RecursiveCharacterTextSplitter.
    """
    settings = get_settings()
    size = chunk_size if chunk_size is not None else settings.CHUNK_SIZE
    overlap = chunk_overlap if chunk_overlap is not None else settings.CHUNK_OVERLAP

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap
    )
    return text_splitter.split_text(text)


def ingest_document(
    file_path: str,
    user_id: Optional[str] = None,
    document_id: Optional[str] = None,
    collection_name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> Dict[str, Any]:
    """
    Ingests a document (.pdf, .docx, .txt, .md), extracts text/pages,
    creates structured metadata with user_id, generates deterministic IDs, and upserts to ChromaDB.
    """
    pages = parse_document_pages(file_path)

    raw_filename = os.path.basename(file_path)
    # Strip leading {doc_id}_ prefix if present for clean metadata filename
    if "_" in raw_filename and len(raw_filename.split("_")[0]) == 16:
        filename = "_".join(raw_filename.split("_")[1:])
    else:
        filename = raw_filename

    file_ext = os.path.splitext(filename)[1].lower().lstrip(".")
    doc_id = document_id or generate_document_id(file_path)
    owner_id = user_id or "global"

    all_chunks: List[str] = []
    all_ids: List[str] = []
    all_metadatas: List[Dict[str, Any]] = []
    global_chunk_idx = 0

    for page_item in pages:
        page_chunks = split_text_into_chunks(page_item["text"])
        for chunk in page_chunks:
            chunk_id = f"{doc_id}_chunk_{global_chunk_idx}"
            metadata = {
                "user_id": owner_id,
                "document_id": doc_id,
                "filename": filename,
                "file_type": file_ext,
                "chunk_id": chunk_id,
                "source": filename,
                "page_number": int(page_item["page_number"])
            }
            all_chunks.append(chunk)
            all_ids.append(chunk_id)
            all_metadatas.append(metadata)
            global_chunk_idx += 1

    stats = upsert_chunks(
        documents=all_chunks,
        ids=all_ids,
        metadatas=all_metadatas,
        collection_name=collection_name,
        client=client
    )

    return {
        "document_id": doc_id,
        "file_path": file_path,
        "filename": filename,
        "file_type": file_ext,
        "num_chunks": len(all_chunks),
        "collection": stats["collection"],
        "total_collection_count": stats["count"]
    }
