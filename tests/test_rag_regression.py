import pytest
from app.core.config import get_settings
from app.services.vectorstore import get_or_create_collection


def test_rag_and_general_fallback(client):
    settings = get_settings()

    # 1. GET /health
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "healthy"

    # 2. GET /ready
    res_ready = client.get("/ready")
    assert res_ready.status_code == 200
    assert res_ready.json()["status"] == "ready"
    assert res_ready.json()["vector_chunks"] >= 1

    # 3. POST /chat (General AI fallback query)
    res_gen = client.post("/chat", json={"question": "What is the capital of Japan?"})
    assert res_gen.status_code == 200
    data_gen = res_gen.json()
    assert data_gen["mode"] == "general"
    assert data_gen["sources"] == []
    assert "Tokyo" in data_gen["answer"]

    # 4. POST /chat (Document RAG query against baseline resume)
    res_rag = client.post("/chat", json={"question": "What are Varma's technical skills and background?"})
    assert res_rag.status_code == 200
    data_rag = res_rag.json()
    assert data_rag["mode"] == "rag"
    assert len(data_rag["sources"]) > 0
    assert any("resume.pdf" in s["filename"] for s in data_rag["sources"])

    # 5. GET /documents
    res_docs = client.get("/documents")
    assert res_docs.status_code == 200
    docs = res_docs.json()["documents"]
    assert len(docs) > 0
    assert any(d["filename"] == "resume.pdf" for d in docs)
