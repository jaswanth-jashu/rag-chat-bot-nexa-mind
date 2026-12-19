import logging
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.document import (
    DocumentContentResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.schemas.auth import MessageResponse
from app.services.documents import (
    save_and_ingest_file,
    list_documents,
    get_document_details,
    delete_document,
    get_document_content,
)

logger = logging.getLogger("nexamind.api.documents")
router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Uploads, parses, and indexes a document for the authenticated user.
    Enforces user ownership on both the file storage and ChromaDB vector embeddings.
    """
    try:
        content = await file.read()
        result = save_and_ingest_file(
            filename=file.filename,
            content=content,
            user_id=current_user.id,
            db=db
        )
        return DocumentUploadResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"User {current_user.id} upload failure for '{file.filename}': {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process document upload: {str(e)}"
        )


@router.get("", response_model=DocumentListResponse)
def get_user_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lists all documents owned by the authenticated user.
    """
    docs = list_documents(user_id=current_user.id, db=db)
    return DocumentListResponse(documents=[DocumentResponse(**d) for d in docs])


@router.get("/{document_id}", response_model=DocumentResponse)
def get_user_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieves metadata for a specific document owned by the authenticated user.
    """
    try:
        details = get_document_details(document_id, user_id=current_user.id, db=db)
        return DocumentResponse(**details)
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.error(f"Error retrieving document '{document_id}' for user {current_user.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document details."
        )


@router.get("/{document_id}/content", response_model=DocumentContentResponse)
def get_user_document_content(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns extracted document text and page-aware preview for the authenticated user.
    The endpoint never trusts user-provided user_id values and only loads files from the
    database-backed storage path for the requested document.
    """
    try:
        content = get_document_content(document_id, user_id=current_user.id, db=db)
        return DocumentContentResponse(**content)
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.error(f"Error retrieving document content '{document_id}' for user {current_user.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document content."
        )


@router.delete("/{document_id}")
def delete_user_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Deletes a document physical file, its vector embeddings, and database record.
    Strictly verifies ownership: User A cannot delete User B's documents.
    """
    try:
        return delete_document(document_id, user_id=current_user.id, db=db)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.error(f"Error deleting document '{document_id}' for user {current_user.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}"
        )
