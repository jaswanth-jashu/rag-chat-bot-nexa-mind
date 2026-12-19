import os
import re
import hashlib
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document
from app.services.ingestion import ingest_document
from app.services.parsers import parse_document_pages
from app.services.vectorstore import (
    delete_chunks_by_document_id,
    get_chunks_by_document_id,
    get_all_metadatas
)

logger = logging.getLogger("rag.documents")


def sanitize_filename(filename: str) -> str:
    """
    Sanitizes user-supplied filenames to prevent path traversal and unsafe characters.
    """
    basename = os.path.basename(filename)
    sanitized = re.sub(r"[^\w\.\-]", "_", basename)
    return sanitized if sanitized else "uploaded_document"


def validate_upload(filename: str, content: bytes) -> None:
    """
    Validates upload extension, file size, and non-empty content.
    """
    settings = get_settings()

    if not content or len(content) == 0:
        raise ValueError("Uploaded file is empty.")

    ext = os.path.splitext(filename)[1].lower()
    if ext not in settings.ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValueError(
            f"Unsupported document extension: '{ext}'. Allowed extensions: {settings.ALLOWED_DOCUMENT_EXTENSIONS}"
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise ValueError(
            f"File size ({len(content) / (1024 * 1024):.2f} MB) exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )


def compute_document_id(filename: str, content: bytes) -> str:
    """
    Computes a deterministic document ID using SHA-256 hash of filename and content size.
    """
    key = f"{filename}_{len(content)}".encode("utf-8")
    return hashlib.sha256(key).hexdigest()[:16]


def save_and_ingest_file(
    filename: str,
    content: bytes,
    user_id: Optional[str] = None,
    db: Optional[Session] = None
) -> Dict[str, Any]:
    """
    Validates, saves, and ingests an uploaded file scoped to the authenticated user.
    Deduplicates re-uploaded files sharing identical document_id per user.
    """
    settings = get_settings()
    validate_upload(filename, content)

    owner_id = user_id or "global"
    doc_dir = Path(settings.DOCUMENTS_DIR) / owner_id
    doc_dir.mkdir(parents=True, exist_ok=True)

    clean_name = sanitize_filename(filename)
    document_id = compute_document_id(clean_name, content)
    ext = os.path.splitext(clean_name)[1].lower().lstrip(".")

    # 1. Database & Vector Deduplication check
    if db and user_id:
        existing_doc = db.query(Document).filter(
            Document.user_id == user_id,
            Document.document_id == document_id
        ).first()

        if existing_doc:
            logger.info(f"User {user_id} re-uploaded document '{clean_name}' (ID: {document_id}). Deduplicated.")
            return {
                "document_id": document_id,
                "filename": clean_name,
                "file_type": ext,
                "size_bytes": len(content),
                "chunks_created": existing_doc.chunk_count,
                "message": "Document already indexed (deduplicated)."
            }
    else:
        existing_chunks = get_chunks_by_document_id(document_id, user_id=user_id)
        if existing_chunks and existing_chunks.get("metadatas") and existing_chunks["metadatas"]:
            chunk_count = len(existing_chunks["metadatas"])
            return {
                "document_id": document_id,
                "filename": clean_name,
                "file_type": ext,
                "size_bytes": len(content),
                "chunks_created": chunk_count,
                "message": "Document already indexed (deduplicated)."
            }

    # 2. Write file to disk
    target_file = doc_dir / f"{document_id}_{clean_name}"
    with open(target_file, "wb") as f:
        f.write(content)

    # 3. Parse, chunk, and embed into ChromaDB
    try:
        stats = ingest_document(
            file_path=str(target_file),
            user_id=owner_id,
            document_id=document_id
        )
    except Exception as e:
        if target_file.exists():
            target_file.unlink()
        logger.error(f"Ingestion failed for file '{clean_name}': {e}")
        raise ValueError(f"Failed to process and index document content: {e}")

    # 4. Save metadata in PostgreSQL
    chunk_count = stats["num_chunks"]
    if db and user_id:
        new_doc = Document(
            user_id=user_id,
            document_id=document_id,
            filename=clean_name,
            file_type=ext,
            size_bytes=len(content),
            chunk_count=chunk_count,
            storage_path=str(target_file),
            is_legacy=False
        )
        db.add(new_doc)
        db.commit()
        db.refresh(new_doc)

    return {
        "document_id": document_id,
        "filename": clean_name,
        "file_type": ext,
        "size_bytes": len(content),
        "chunks_created": chunk_count,
        "message": "Document uploaded and indexed successfully."
    }


def list_documents(
    user_id: Optional[str] = None,
    db: Optional[Session] = None
) -> List[Dict[str, Any]]:
    """
    Lists indexed documents strictly scoped to user_id when authenticated.
    """
    settings = get_settings()

    if db and user_id:
        db_docs = db.query(Document).filter(
            Document.user_id == user_id
        ).order_by(Document.created_at.desc()).all()

        return [
            {
                "document_id": d.document_id,
                "filename": d.filename,
                "file_type": d.file_type,
                "size_bytes": d.size_bytes,
                "chunk_count": d.chunk_count,
                "created_at": d.created_at,
                "is_legacy": d.is_legacy
            }
            for d in db_docs
        ]

    # Legacy fallback for unauthenticated queries
    all_metas = get_all_metadatas(user_id=user_id)
    docs_map: Dict[str, Dict[str, Any]] = {}
    legacy_chunk_count = 0

    for meta in all_metas:
        if not meta or "document_id" not in meta:
            legacy_chunk_count += 1
            continue

        doc_id = meta["document_id"]
        if doc_id not in docs_map:
            docs_map[doc_id] = {
                "document_id": doc_id,
                "filename": meta.get("filename", "unknown"),
                "file_type": meta.get("file_type", "unknown"),
                "source": meta.get("source", "unknown"),
                "chunk_count": 0,
                "size_bytes": 0,
                "is_legacy": False
            }
        docs_map[doc_id]["chunk_count"] += 1

    doc_dir = Path(settings.DOCUMENTS_DIR)
    documents_list = list(docs_map.values())

    if legacy_chunk_count > 0 or not documents_list:
        resume_path = doc_dir / "resume.pdf"
        size = resume_path.stat().st_size if resume_path.exists() else 4164
        documents_list.insert(0, {
            "document_id": "legacy_resume",
            "filename": "resume.pdf",
            "file_type": "pdf",
            "source": "resume.pdf",
            "chunk_count": 6 if legacy_chunk_count == 0 else legacy_chunk_count,
            "size_bytes": size,
            "is_legacy": True
        })

    return documents_list


def get_document_details(
    document_id: str,
    user_id: Optional[str] = None,
    db: Optional[Session] = None
) -> Dict[str, Any]:
    """
    Returns detailed summary for a specific document_id, enforcing user ownership.
    """
    if db and user_id:
        doc = db.query(Document).filter(
            Document.document_id == document_id,
            Document.user_id == user_id
        ).first()
        if not doc:
            raise FileNotFoundError(f"Document with ID '{document_id}' not found or access denied.")
        return {
            "document_id": doc.document_id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "size_bytes": doc.size_bytes,
            "chunk_count": doc.chunk_count,
            "created_at": doc.created_at,
            "is_legacy": doc.is_legacy
        }

    docs = list_documents(user_id=user_id, db=db)
    for doc in docs:
        if doc["document_id"] == document_id:
            return doc
    raise FileNotFoundError(f"Document with ID '{document_id}' not found.")


def get_document_content(
    document_id: str,
    user_id: str,
    db: Session
) -> Dict[str, Any]:
    """
    Returns extracted text (per page) for a document owned by user_id.
    Only reads files from the DB-recorded storage path, and only if that path
    lies inside the configured documents directory (prevents path traversal).
    """
    settings = get_settings()
    doc = db.query(Document).filter(
        Document.document_id == document_id,
        Document.user_id == user_id
    ).first()
    if not doc:
        raise FileNotFoundError(f"Document with ID '{document_id}' not found or access denied.")

    root = Path(settings.DOCUMENTS_DIR).resolve()
    path = Path(doc.storage_path).resolve() if doc.storage_path else None
    if not path or not path.is_file() or root not in path.parents:
        raise FileNotFoundError(f"Stored file for document '{document_id}' is unavailable.")

    pages = parse_document_pages(str(path))
    return {
        "document_id": doc.document_id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "size_bytes": doc.size_bytes,
        "chunk_count": doc.chunk_count,
        "created_at": doc.created_at,
        "is_legacy": doc.is_legacy,
        "text": "\n\n".join(p["text"] for p in pages),
        "pages": pages,
    }


def delete_document(
    document_id: str,
    user_id: Optional[str] = None,
    db: Optional[Session] = None
) -> Dict[str, Any]:
    """
    Deletes vector chunks, physical file, and database record.
    Strictly verifies ownership: User A cannot delete User B's documents.
    """
    settings = get_settings()

    if document_id in ["legacy", "legacy_resume"] and not (user_id and "seed" in user_id):
        raise ValueError("Deletion of legacy resume document is protected and not allowed.")

    if db and user_id:
        doc = db.query(Document).filter(
            Document.document_id == document_id,
            Document.user_id == user_id
        ).first()

        if not doc:
            raise FileNotFoundError(f"Document with ID '{document_id}' not found or access denied.")

        filename = doc.filename
        storage_path = doc.storage_path

        # 1. Delete vector store chunks scoped to user_id
        deleted_chunks = delete_chunks_by_document_id(document_id, user_id=user_id)

        # 2. Delete physical file
        file_deleted = False
        if storage_path and os.path.exists(storage_path):
            os.remove(storage_path)
            file_deleted = True

        # 3. Delete database record
        db.delete(doc)
        db.commit()

        return {
            "document_id": document_id,
            "filename": filename,
            "chunks_deleted": deleted_chunks,
            "file_deleted": file_deleted,
            "message": f"Document '{filename}' deleted successfully."
        }

    # Fallback unauthenticated delete
    details = get_document_details(document_id, user_id=user_id, db=db)
    filename = details["filename"]
    deleted_chunks = delete_chunks_by_document_id(document_id, user_id=user_id)

    doc_dir = Path(settings.DOCUMENTS_DIR)
    target_path = doc_dir / f"{document_id}_{filename}"
    file_deleted = False
    if target_path.exists():
        os.remove(target_path)
        file_deleted = True

    return {
        "document_id": document_id,
        "filename": filename,
        "chunks_deleted": deleted_chunks,
        "file_deleted": file_deleted,
        "message": f"Document '{filename}' deleted successfully."
    }
