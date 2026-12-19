# NexaMind — API Reference

All protected endpoints require an `Authorization: Bearer <access_token>` header.

---

## 1. System Probes
- `GET /health`: Lightweight liveness check (`{"status": "healthy"}`).
- `GET /ready`: Readiness probe verifying ChromaDB, Groq model, and PostgreSQL database status.

---

## 2. Authentication Endpoints (`/api/v1/auth`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register/email` | Register new account with email & password | No |
| `POST` | `/api/v1/auth/verify/email` | Verify email address using received token | No |
| `POST` | `/api/v1/auth/register/phone` | Request OTP for phone registration | No |
| `POST` | `/api/v1/auth/verify/phone` | Verify phone OTP and obtain session tokens | No |
| `POST` | `/api/v1/auth/login` | Login with email and password | No |
| `POST` | `/api/v1/auth/send-otp` | Request a one-time login/verification code | No |
| `POST` | `/api/v1/auth/verify-otp` | Verify OTP code and return tokens | No |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token and issue new access token | No |
| `POST` | `/api/v1/auth/logout` | Revoke active refresh session | No |
| `GET` | `/api/v1/auth/me` | Fetch authenticated user profile | **Yes** |
| `PATCH` | `/api/v1/auth/me` | Update profile name and avatar URL | **Yes** |

---

## 3. Document Endpoints (`/api/v1/documents`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/documents/upload` | Upload and index a document (.pdf, .docx, .txt, .md) | **Yes** |
| `GET` | `/api/v1/documents` | List all documents owned by authenticated user | **Yes** |
| `GET` | `/api/v1/documents/{document_id}` | Retrieve details for a specific document | **Yes** |
| `DELETE` | `/api/v1/documents/{document_id}` | Delete document file, vectors, and metadata | **Yes** |

---

## 4. Conversation Endpoints (`/api/v1/conversations`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/conversations` | List user conversations with message counts | **Yes** |
| `POST` | `/api/v1/conversations` | Create a new conversation thread | **Yes** |
| `GET` | `/api/v1/conversations/{id}` | Retrieve message history for conversation | **Yes** |
| `PATCH` | `/api/v1/conversations/{id}` | Rename conversation title | **Yes** |
| `DELETE` | `/api/v1/conversations/{id}` | Delete conversation and messages | **Yes** |

---

## 5. Chat Endpoint (`/api/v1/chat`)

- `POST /api/v1/chat`:
  - **Auth**: Required (`Bearer <token>`).
  - **Payload**:
    ```json
    {
      "question": "What does the quarterly report state about revenue?",
      "conversation_id": "optional-uuid"
    }
    ```
  - **Response**:
    ```json
    {
      "question": "What does the quarterly report state about revenue?",
      "answer": "The quarterly report indicates...",
      "mode": "rag",
      "sources": [
        {
          "document_id": "90e6ab4f...",
          "filename": "q3_report.pdf",
          "page_number": 4,
          "chunk_id": "90e6ab4f..._chunk_2"
        }
      ],
      "conversation_id": "c0b2a977f16b"
    }
    ```
