import io
import pytest
from tests.conftest import make_user, auth_header


def test_cross_user_document_isolation(client, db):
    # 1. Create two distinct users
    user_a = make_user(db, email="alice_doc@example.com", verified=True)
    user_b = make_user(db, email="bob_doc@example.com", verified=True)

    headers_a = auth_header(user_a)
    headers_b = auth_header(user_b)

    # 2. User A uploads Document A
    doc_content = b"Confidential financial statement for Alice: Net profit is $1,250,000 in Q3."
    files = {"file": ("alice_financials.txt", io.BytesIO(doc_content), "text/plain")}
    res_upload = client.post("/api/v1/documents/upload", headers=headers_a, files=files)
    assert res_upload.status_code == 200
    doc_a_id = res_upload.json()["document_id"]

    # 3. User A can see their document
    res_docs_a = client.get("/api/v1/documents", headers=headers_a)
    assert res_docs_a.status_code == 200
    docs_a = res_docs_a.json()["documents"]
    assert any(d["document_id"] == doc_a_id for d in docs_a)

    # 4. User B CANNOT see User A's document in document listing
    res_docs_b = client.get("/api/v1/documents", headers=headers_b)
    assert res_docs_b.status_code == 200
    docs_b = res_docs_b.json()["documents"]
    assert not any(d["document_id"] == doc_a_id for d in docs_b)

    # 5. User B CANNOT get details for User A's document (IDOR attempt)
    res_detail_b = client.get(f"/api/v1/documents/{doc_a_id}", headers=headers_b)
    assert res_detail_b.status_code in [403, 404]

    # 6. User B CANNOT delete User A's document
    res_delete_b = client.delete(f"/api/v1/documents/{doc_a_id}", headers=headers_b)
    assert res_delete_b.status_code in [403, 404]

    # Verify Document A still exists and is owned by User A
    res_detail_a = client.get(f"/api/v1/documents/{doc_a_id}", headers=headers_a)
    assert res_detail_a.status_code == 200

    # 7. User A can delete their own document
    res_delete_a = client.delete(f"/api/v1/documents/{doc_a_id}", headers=headers_a)
    assert res_delete_a.status_code == 200


def test_cross_user_conversation_isolation(client, db):
    user_a = make_user(db, email="alice_conv@example.com", verified=True)
    user_b = make_user(db, email="bob_conv@example.com", verified=True)

    headers_a = auth_header(user_a)
    headers_b = auth_header(user_b)

    # 1. User A creates Conversation A
    res_create = client.post("/api/v1/conversations", headers=headers_a, json={
        "title": "Alice Secret Project"
    })
    assert res_create.status_code == 201
    conv_a_id = res_create.json()["id"]

    # 2. User A sees Conversation A
    res_list_a = client.get("/api/v1/conversations", headers=headers_a)
    assert res_list_a.status_code == 200
    assert any(c["id"] == conv_a_id for c in res_list_a.json())

    # 3. User B CANNOT see Conversation A
    res_list_b = client.get("/api/v1/conversations", headers=headers_b)
    assert res_list_b.status_code == 200
    assert not any(c["id"] == conv_a_id for c in res_list_b.json())

    # 4. User B CANNOT access Conversation A detail (IDOR attempt)
    res_get_b = client.get(f"/api/v1/conversations/{conv_a_id}", headers=headers_b)
    assert res_get_b.status_code == 404

    # 5. User B CANNOT rename Conversation A
    res_patch_b = client.patch(f"/api/v1/conversations/{conv_a_id}", headers=headers_b, json={
        "title": "Hacked Title"
    })
    assert res_patch_b.status_code == 404

    # 6. User B CANNOT delete Conversation A
    res_del_b = client.delete(f"/api/v1/conversations/{conv_a_id}", headers=headers_b)
    assert res_del_b.status_code == 404


def test_cross_user_vector_retrieval_isolation(client, db):
    user_a = make_user(db, email="alice_rag@example.com", verified=True)
    user_b = make_user(db, email="bob_rag@example.com", verified=True)

    headers_a = auth_header(user_a)
    headers_b = auth_header(user_b)

    # User A uploads document with secret phrase
    secret_code = "ALPHA_ZEBRA_SECRET_CODE_987654"
    content = f"Project Nexus security clearance passphrase is {secret_code}."
    files = {"file": ("nexus_security.txt", io.BytesIO(content.encode("utf-8")), "text/plain")}
    res_upload = client.post("/api/v1/documents/upload", headers=headers_a, files=files)
    assert res_upload.status_code == 200

    # User B queries for Project Nexus security clearance
    # User B must NOT retrieve User A's document chunks
    res_chat_b = client.post("/api/v1/chat", headers=headers_b, json={
        "question": "What is the Project Nexus security clearance passphrase?"
    })
    assert res_chat_b.status_code == 200
    data_b = res_chat_b.json()
    # Should fall back to general mode or not contain User A's secret
    assert data_b["sources"] == []
    assert secret_code not in data_b["answer"]
    assert data_b["mode"] == "general"

    # User A queries for their own document
    res_chat_a = client.post("/api/v1/chat", headers=headers_a, json={
        "question": "What is the Project Nexus security clearance passphrase?"
    })
    assert res_chat_a.status_code == 200
    data_a = res_chat_a.json()
    assert data_a["mode"] == "rag"
    assert len(data_a["sources"]) > 0
    assert any(s["filename"] == "nexus_security.txt" for s in data_a["sources"])
