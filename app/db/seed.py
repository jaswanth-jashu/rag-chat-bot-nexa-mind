import os
import shutil
import logging
from pathlib import Path
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.models.document import Document
from app.services.vectorstore import get_or_create_collection
from app.services.ingestion import ingest_document

logger = logging.getLogger("nexamind.seed")
settings = get_settings()


def seed_demo_user_and_legacy_data(db: Session) -> User:
    """
    Idempotent initialization script that seeds the Demo/Admin user and
    migrates existing unassigned ChromaDB chunks and resume.pdf to this user,
    preventing data leaks to newly registered public users while maintaining
    full backward compatibility for existing regression tests.
    """
    # 1. Seed or retrieve Demo User
    demo_email = settings.SEED_USER_EMAIL.lower()
    seed_user = db.query(User).filter(User.email == demo_email).first()

    if not seed_user:
        seed_user = User(
            email=demo_email,
            password_hash=hash_password(settings.SEED_USER_PASSWORD),
            name=settings.SEED_USER_NAME,
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            email_verified=True,
            phone_verified=False
        )
        db.add(seed_user)
        db.commit()
        db.refresh(seed_user)
        logger.info(f"Created seed user: {demo_email} (ID: {seed_user.id})")
    else:
        logger.info(f"Seed user already exists: {demo_email} (ID: {seed_user.id})")

    # 2. Inspect ChromaDB for unassigned / legacy chunks
    try:
        col = get_or_create_collection()
        all_data = col.get(include=["metadatas", "documents"])

        if all_data and all_data.get("ids"):
            ids = all_data["ids"]
            metas = all_data.get("metadatas") or []
            docs = all_data.get("documents") or []

            updated_ids = []
            updated_metas = []
            updated_docs = []

            for chunk_id, meta, doc_text in zip(ids, metas, docs):
                m = dict(meta) if meta else {}
                # If chunk has no user_id or is marked legacy, associate with seed_user
                if "user_id" not in m or m.get("user_id") in [None, "", "global", "legacy"]:
                    m["user_id"] = seed_user.id
                    if "document_id" not in m:
                        m["document_id"] = "legacy_resume"
                    if "filename" not in m:
                        m["filename"] = "resume.pdf"
                    if "file_type" not in m:
                        m["file_type"] = "pdf"
                    updated_ids.append(chunk_id)
                    updated_metas.append(m)
                    updated_docs.append(doc_text)

            if updated_ids:
                col.upsert(
                    ids=updated_ids,
                    metadatas=updated_metas,
                    documents=updated_docs
                )
                logger.info(f"Migrated {len(updated_ids)} legacy ChromaDB chunks to seed user {seed_user.id}.")
    except Exception as e:
        logger.warning(f"ChromaDB legacy migration skipped or encountered notice: {e}")

    # 3. Ensure physical file & DB record for resume.pdf belong to seed user
    doc_dir = Path(settings.DOCUMENTS_DIR)
    legacy_resume = doc_dir / "resume.pdf"
    user_doc_dir = doc_dir / seed_user.id
    user_doc_dir.mkdir(parents=True, exist_ok=True)
    target_resume = user_doc_dir / "legacy_resume_resume.pdf"

    # 2b. Fresh install (no resume anywhere): ingest the bundled fictional sample resume
    #     so the demo account has a baseline document to chat with.
    sample_chunks = None
    sample_resume = Path("samples") / "resume.pdf"
    if sample_resume.exists() and not legacy_resume.exists() and not target_resume.exists():
        try:
            doc_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sample_resume, legacy_resume)
            stats = ingest_document(
                file_path=str(legacy_resume),
                user_id=seed_user.id,
                document_id="legacy_resume",
            )
            sample_chunks = stats["num_chunks"]
            logger.info(f"Ingested sample resume ({sample_chunks} chunks) for seed user.")
        except Exception as e:
            logger.warning(f"Sample resume ingestion skipped: {e}")

    if legacy_resume.exists() and not target_resume.exists():
        shutil.copy2(legacy_resume, target_resume)

    existing_doc_record = db.query(Document).filter(
        Document.user_id == seed_user.id,
        Document.document_id == "legacy_resume"
    ).first()

    if not existing_doc_record:
        size = target_resume.stat().st_size if target_resume.exists() else 4164
        doc_record = Document(
            user_id=seed_user.id,
            document_id="legacy_resume",
            filename="resume.pdf",
            file_type="pdf",
            size_bytes=size,
            chunk_count=sample_chunks or 6,
            storage_path=str(target_resume if target_resume.exists() else legacy_resume),
            is_legacy=True
        )
        db.add(doc_record)
        db.commit()
        logger.info(f"Created Document DB record for resume.pdf linked to seed user {seed_user.id}.")

    return seed_user
