import os

import pytest

from app.models.document import Document
from app.core.security import hash_password
from app.models.user import User, UserRole, UserStatus
from app.core.config import get_settings
from app.core.security import create_access_token


def make_user(db, email: str, password: str = "TestPassword123!", verified: bool = True) -> User:
    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        name=email.split("@")[0].capitalize(),
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        email_verified=verified,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_header(user: User) -> dict:
    token = create_access_token(user_id=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def test_user_can_retrieve_own_document_content(client, db):
    user = make_user(db, "owner@example.com")
    res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("alpha.txt", b"Alpha content for the owner.", "text/plain")},
        headers=auth_header(user),
    )
    assert res.status_code == 200
    doc_id = res.json()["document_id"]

    content_res = client.get(f"/api/v1/documents/{doc_id}/content", headers=auth_header(user))
    assert content_res.status_code == 200
    body = content_res.json()
    assert body["document_id"] == doc_id
    assert body["filename"] == "alpha.txt"
    assert "Alpha content" in body["text"]
    assert "storage_path" not in body


def test_user_cannot_retrieve_other_users_document_content(client, db):
    owner = make_user(db, "owner2@example.com")
    intruder = make_user(db, "intruder@example.com")

    res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("private.txt", b"private document text", "text/plain")},
        headers=auth_header(owner),
    )
    assert res.status_code == 200
    doc_id = res.json()["document_id"]

    blocked = client.get(f"/api/v1/documents/{doc_id}/content", headers=auth_header(intruder))
    assert blocked.status_code == 404


def test_unauthenticated_users_cannot_access_document_content(client, db):
    user = make_user(db, "owner3@example.com")
    res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("secure.txt", b"secure text", "text/plain")},
        headers=auth_header(user),
    )
    assert res.status_code == 200
    doc_id = res.json()["document_id"]

    unauth = client.get(f"/api/v1/documents/{doc_id}/content")
    assert unauth.status_code == 401


def test_invalid_document_id_returns_not_found(client, db):
    user = make_user(db, "owner4@example.com")
    missing = client.get("/api/v1/documents/not-real-id/content", headers=auth_header(user))
    assert missing.status_code == 404


def test_deleted_document_is_handled_safely(client, db):
    user = make_user(db, "owner5@example.com")
    res = client.post(
        "/api/v1/documents/upload",
        files={"file": ("gone.txt", b"This content will be removed", "text/plain")},
        headers=auth_header(user),
    )
    assert res.status_code == 200
    doc_id = res.json()["document_id"]

    db_doc = db.query(Document).filter(Document.document_id == doc_id, Document.user_id == user.id).first()
    assert db_doc is not None
    db.delete(db_doc)
    db.commit()

    gone = client.get(f"/api/v1/documents/{doc_id}/content", headers=auth_header(user))
    assert gone.status_code == 404
