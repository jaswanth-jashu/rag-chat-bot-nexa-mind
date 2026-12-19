# NexaMind — Codebase Architecture & Multi-User Audit
**Audit Date**: September 20, 2026  
**System Status**: Functional Local Single-User Application  
**Target Goal**: Secure, Scalable, Public Multi-User AI Platform (Phase 1)

---

## 1. Executive Summary

NexaMind is currently an AI-powered document chatbot (RAG) built using **FastAPI**, **ChromaDB**, **LangChain text splitters**, **Groq LLM (`openai/gpt-oss-120b`)**, and a **React 19 + Vite** frontend. 

The application is functional for a single local user:
- Uploads and parses PDF, DOCX, TXT, and MD files.
- Extracts text, splits into chunks, and embeds them into a local ChromaDB vector store.
- Supports conversational question-answering with Groq, utilizing a dual-mode response strategy (Document-Grounded RAG with citations vs. General Knowledge Fallback).
- Contextualizes multi-turn follow-up questions using in-memory conversation history.

However, the current architecture **completely lacks user identity, persistence, authentication, and authorization**. All vector chunks, uploaded files, and chat sessions are globally shared or ephemeral.

---

## 2. Current Architecture & Components

```
┌───────────────────────────────────────────────────────────────────┐
│                      Client Browser (React 19)                    │
│                 App.jsx (Single-page, no routing)                 │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │ HTTP / JSON
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend (app/main.py)                │
│             Global Routes: /chat, /documents, /health, /ready     │
└──────┬──────────────┬──────────────┬──────────────┬───────────────┘
       │              │              │              │
       ▼              ▼              ▼              ▼
┌─────────────┐┌─────────────┐┌─────────────┐┌─────────────┐
│  Documents  ││   Memory    ││ Vectorstore ││  Groq LLM   │
│  Service    ││   Service   ││ (ChromaDB)  ││   Client    │
│(Local Disk) ││ (In-Memory) ││(Local Store)││ (Cloud API) │
└─────────────┘└─────────────┘└─────────────┘└─────────────┘
```

### 2.1 Backend Structure

| File Path | Role & Purpose | Current State / Notes |
| :--- | :--- | :--- |
| `app/main.py` | FastAPI application entrypoint, lifespan, CORS, middleware, and all API routes | 301 lines. All endpoints (`/chat`, `/documents/*`, `/health`, `/ready`) are registered directly on `app`. Serves frontend index at `/`. |
| `app/core/config.py` | Environment configuration via Pydantic `BaseSettings` | Reads `.env`. Validates `GROQ_API_KEY`. Sets default ChromaDB collection (`resume_collection`) and RAG hyperparameters. |
| `app/config.py` | Root-level config placeholder | **Obsolete / Empty (0 bytes)**. |
| `app/services/documents.py` | Document upload validation, hashing, deduplication, listing, and deletion | Saves files to `data/documents/{doc_id}_{filename}`. Reconstructs document metadata by querying all ChromaDB chunks. |
| `app/services/ingestion.py` | Parsing, chunking (`RecursiveCharacterTextSplitter`), and upserting | Coordinates parsing and metadata generation (`document_id`, `filename`, `file_type`, `chunk_id`, `source`, `page_number`). |
| `app/services/parsers.py` | File format parsing | Supports `.pdf` (`pypdf`), `.docx` (`python-docx`), `.txt`, and `.md`. Extracts per-page text for PDFs. |
| `app/services/vectorstore.py` | ChromaDB vector store interface | Uses `chromadb.PersistentClient`. Manages collections, chunk upsert, chunk deletion, and vector similarity retrieval with distance threshold (`1.60`). |
| `app/services/memory.py` | Conversation history and query contextualization | In-memory Python dictionary `_sessions`. Rephrases follow-up queries containing pronouns via Groq prompt. |
| `app/frontend/index.html` | Legacy single-page HTML client ("Varma AI") | **Obsolete file**; predecessor to the React Vite frontend. |

### 2.2 Frontend Structure

| Directory / File | Technology | Description |
| :--- | :--- | :--- |
| `frontend/` | React 19.2, Vite 8.2 | Modern ChatGPT-style dark mode interface. |
| `frontend/src/App.jsx` | React SPA | Manages all UI states: chat message stream, document upload drag-and-drop, document listing, deletion, quick prompts, citations rendering. |
| `frontend/src/App.css` | Vanilla CSS | Custom dark theme styling, responsive sidebar drawer, code block highlighting, source pills. |
| `frontend/package.json` | Dependencies | `react`, `react-dom`, `react-markdown`, `remark-gfm`, `vite`, `oxlint`. (No client routing library like `react-router-dom` yet). |

---

## 3. Detailed Technical Flows

### 3.1 Document Ingestion Flow
1. User uploads a file via `POST /documents/upload` (`multipart/form-data`).
2. `validate_upload()` verifies extension (`.pdf`, `.docx`, `.txt`, `.md`) and size (<= 10MB).
3. `compute_document_id()` generates SHA-256 hash from `clean_name` and file size.
4. If chunks for `document_id` already exist in ChromaDB, the upload is skipped (deduplicated).
5. Physical file is written to `data/documents/{document_id}_{filename}`.
6. `parse_document_pages()` extracts text (per page for PDF, whole text for other formats).
7. `split_text_into_chunks()` splits text into 500-character chunks with 50-character overlap.
8. `upsert_chunks()` writes embeddings to ChromaDB collection (`resume_collection`).

### 3.2 RAG Query & Dual-Response Flow
1. User sends message via `POST /chat` with `question` and optional `conversation_id`.
2. Backend generates `conversation_id` if missing.
3. `memory_service.contextualize_query()` rephrases query into standalone query if prior history exists and reference keywords (e.g. "it", "they", "this", "previous") are found.
4. `retrieve_documents()` queries ChromaDB with top_k=3 chunks, filtering out chunks with L2 distance > 1.60.
5. **Branching**:
   - **RAG Mode** (>= 1 chunk passed threshold): Combines chunk texts into prompt context, sets `temperature = 0.0`, prompts Groq to answer strictly from context.
   - **General Knowledge Fallback Mode** (0 chunks passed threshold): Sets `temperature = 0.7`, prompts Groq with `GENERAL_SYSTEM_PROMPT` to answer from general knowledge.
6. Groq returns response.
7. `memory_service.add_turn()` stores user message and assistant answer in memory.
8. API returns `{ question, answer, mode, sources, conversation_id }`.

---

## 4. Current Database & Vector Store Usage

- **Relational / SQL Database**: **None**. No PostgreSQL or SQLite relational database is active.
- **Vector Database**: **ChromaDB** (`PersistentClient` stored in `./chroma_db`).
  - Stores all vector embeddings in a single collection (`resume_collection`).
  - Stores SQLite metadata file `chroma.sqlite3`.
- **File Storage**: Local filesystem directory `data/documents/`.

---

## 5. Existing Strengths

1. **Clean Separation of Service Concerns**: Document parsing, chunking, vector storage, memory, and LLM communication are cleanly separated into dedicated modules (`parsers.py`, `ingestion.py`, `vectorstore.py`, `memory.py`).
2. **Deterministic Deduplication**: Document content and size hashing prevents duplicate embeddings and saves compute/storage.
3. **Dual-Mode Intelligence**: Graceful fallback from document-grounded RAG to general knowledge prevents unhelpful failures when documents lack answers.
4. **Citation Grounding**: Every document-grounded answer returns exact document names and page numbers.
5. **Contextual Query Reformulation**: Contextual rephrasing allows natural follow-up queries (e.g. "What did he study there?").
6. **Polished UI**: Modern, responsive dark-mode chat interface with drag-and-drop file upload, copyable code blocks, and markdown formatting.

---

## 6. Critical Security Vulnerabilities & Architectural Gaps

| Area | Current Behavior | Vulnerability / Limitation |
| :--- | :--- | :--- |
| **Authentication** | None. All endpoints are public and anonymous. | Anyone with network access can query, upload, list, or delete documents. |
| **User Identity** | Absent across all models, services, and APIs. | No concept of `user_id`. Cannot distinguish between different users. |
| **Data Isolation (IDOR)** | Global ChromaDB collection; global `data/documents` folder. | Any query searches all users' documents. Any user could delete another user's files. |
| **Session Persistence** | Ephemeral in-memory dictionary (`ConversationMemory._sessions`). | All conversations and chat histories are permanently lost upon server restart or multi-worker scaling. |
| **Vector Isolation** | ChromaDB chunks lack `user_id` metadata. Vector search performs no tenant filtering. | Complete vector data leakage between users. |
| **Database Tier** | No relational database. PostgreSQL is completely absent. | Cannot store user profiles, passwords, verification tokens, OTPs, or audit logs. |
| **Frontend Routing** | Monolithic `App.jsx` with no routing, login, registration, or auth state. | Cannot protect application views or handle authenticated user sessions. |

---

## 7. Required Phase 1 Changes

1. **Database Tier (PostgreSQL + SQLAlchemy 2.x + Alembic)**:
   - Introduce PostgreSQL connection layer with SQLAlchemy 2.x engine and session factory.
   - Set up Alembic migration management.
   - Define data models: `User`, `UserSession`, `Document`, `Conversation`, `Message`, `OTPVerification`.
2. **User & Auth Foundation**:
   - `User` model with UUID, `email`, `phone`, `password_hash`, `email_verified`, `phone_verified`, `role` (USER, ADMIN), `status` (ACTIVE, SUSPENDED, DELETED), timestamps.
   - Password hashing using `bcrypt` (already installed in venv).
   - Email verification flow with secure time-limited tokens.
   - Phone OTP architecture with pluggable provider interface (`SMSProvider`, `EmailProvider`) and safe local dev logging/mocking.
   - Secure token/session management (JWT / bearer tokens or secure session cookies).
   - Server-side rate limiting and brute-force protection.
3. **User-Scoped Vector Store & Storage**:
   - Add `user_id` metadata to every indexed chunk in ChromaDB.
   - Enforce `where={"user_id": authenticated_user_id}` on all ChromaDB queries, retrievals, and deletions.
   - Scope physical document paths to user directories (`data/documents/{user_id}/...`).
   - Migrate legacy resume document to a designated demo/seed user so existing data remains functional without leaking.
4. **Persistent Conversations**:
   - Store conversations and messages in PostgreSQL linked to `user_id`.
   - Update `memory_service` to persist turns in PostgreSQL.
   - Add conversation management endpoints (create, list, get, rename, delete).
5. **API Restructuring**:
   - Migrate endpoints into modular FastAPI `APIRouter` structure (`api/v1/auth.py`, `api/v1/documents.py`, `api/v1/chat.py`, `api/v1/conversations.py`).
   - Implement `get_current_user` FastAPI dependency for strict server-side authorization.
6. **Frontend Modernization**:
   - Introduce client routing or view switching for Login, Registration, Email Verification, Phone OTP, Profile, and Chat.
   - Maintain authentication tokens safely.
   - Render user-specific conversations and documents.
   - Preserve existing ChatGPT-style UI aesthetic.

---

## 8. Potential Breaking Points & Mitigations

| Risk / Breaking Point | Impact | Mitigation Strategy |
| :--- | :--- | :--- |
| **Existing ChromaDB data breaking** | Retrieval could fail if existing chunks lack `user_id` metadata. | Implement backward-compatible metadata handling: Provide a migration/enrichment utility that maps legacy chunks to a baseline demo/admin user. |
| **PostgreSQL availability in local dev** | If local PostgreSQL is not currently running or configured, backend startup could crash. | Configure robust connection settings via `DATABASE_URL` with informative error messaging on connection failure; provide SQLite fallback for automated unit testing (`TESTING=True`). |
| **Frontend breaking changes** | Replacing `App.jsx` completely could break the working chat/upload UX. | Incrementally wrap the existing chat layout inside an authenticated view while adding dedicated modal/views for Auth/Profile. |
| **RAG Regression** | Changes to retrieval query or threshold could degrade answer quality. | Keep Groq model parameters, distance threshold (`1.60`), top_k (`3`), and prompt templates intact. Run regression tests against baseline resume queries. |
