# NexaMind — Scalable Multi-User AI Knowledge Platform

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy%202.x-blue)
![ChromaDB](https://img.shields.io/badge/ChromaDB-VectorStore-orange)
![Groq](https://img.shields.io/badge/Groq-Llama%203.3%20%2F%20GPT--OSS--120b-purple)
![React](https://img.shields.io/badge/React-19.2+-61dafb)

**NexaMind** is a secure, multi-user **AI Knowledge Assistant** that combines user-scoped document Retrieval-Augmented Generation (RAG) with general AI reasoning. Built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.x**, **Alembic**, **ChromaDB**, **Groq LLM (`openai/gpt-oss-120b`)**, and a modern ChatGPT-like **React 19 + Vite** interface.

---

## 🌟 Key Features

- **Multi-Tenant Document RAG**: Upload, parse, and query PDF (`.pdf`), Word (`.docx`), Plain Text (`.txt`), and Markdown (`.md`) documents strictly isolated to your authenticated account.
- **Dual Authentication**:
  - **Email Verification**: Sign up with email and verify your account via time-limited secure tokens.
  - **Phone OTP**: Passwordless registration and login via 6-digit SMS verification codes.
- **Persistent Multi-Turn Conversations**: Chat sessions are persisted in PostgreSQL with conversation history and thread renaming/deletion.
- **Smart Vector Retrieval & User Isolation**: ChromaDB vector retrieval strictly filters by authenticated `user_id` (`where={"user_id": user_id}`). User A cannot access User B's documents, conversations, or vector embeddings.
- **Dual Response Architecture**:
  - **📄 Document-Grounded Mode**: Answers grounded strictly in your uploaded documents when relevant context exists, accompanied by exact file and page citations.
  - **🌐 General Knowledge Fallback**: Gracefully routes to general AI knowledge when documents do not contain the answer.
- **SHA-256 Content Deduplication**: Automatically detects duplicate file uploads per user to save vector storage and compute.
- **Modern ChatGPT-Like Interface**: Sleek dark mode UI with markdown rendering, copyable code blocks, drag-and-drop document upload, user profile modal, and conversation drawer.
- **Production Hardened**: Password hashing via `bcrypt`, short-lived JWT access tokens with rotating database-backed refresh sessions, CORS configuration, and security HTTP headers.

---

## 🏗️ Architecture Overview

```
[ User Browser ]
       │
       ▼
[ React 19 / Vite Frontend ] ──( JWT Auth / REST API )──► [ FastAPI Backend ]
                                                                 │
                   ┌──────────────────────────────┬──────────────┴──────────────┬─────────────────────────────┐
                   ▼                              ▼                             ▼                             ▼
         [ PostgreSQL (SQLAlchemy 2.x) ]    [ ChromaDB Store ]       [ Document Storage ]              [ Groq LLM API ]
         - Users & Sessions                 - Tenant Vector Chunks   - Scoped: /data/documents/{id}/   - openai/gpt-oss-120b
         - Conversations & Messages         (where user_id = ...)
         - Document Metadata & Audit
```

---

## 🚀 Quick Start (Local Setup)

### Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL (or automated SQLite fallback for local test mode)
- Groq API Key ([Get one here](https://console.groq.com/))

---

### 1. Backend Setup

```bash
# Clone the repository
git clone https://github.com/your-username/rag-chat-bot.git
cd "RAG CHAT BOT"

# Create and activate Python virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install backend dependencies
pip install -r requirements.txt

# Configure Environment Variables
cp .env.example .env
```

Edit `.env` and set your credentials:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/nexamind
SECRET_KEY=your_secure_random_secret_key_at_least_32_characters
```

#### Run Database Migrations:
```bash
alembic upgrade head
```

#### Start FastAPI Server:
```bash
python -m uvicorn app.main:app --reload --port 8000
```
Backend will be available at: `http://127.0.0.1:8000`  
API Swagger Docs: `http://127.0.0.1:8000/docs`

---

### 2. Frontend Setup

Open a new terminal window:
```bash
cd frontend

# Install frontend dependencies
npm install

# Start Vite development server
npm run dev
```
Frontend will run at: `http://localhost:5173`

---

## 🧪 Running Tests

The test suite validates authentication, token rotation, cross-user isolation, IDOR prevention, and RAG regression:

```powershell
# Run the complete test suite
$env:TESTING="true"; .\venv\Scripts\pytest.exe tests/ -v
```

---

## 📡 API Reference Overview

### Health & Readiness Probes
- `GET /health`: Liveness probe (`{"status": "healthy"}`).
- `GET /ready`: Readiness probe checking ChromaDB, Groq model, and PostgreSQL connectivity.

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register/email`: Email registration.
- `POST /api/v1/auth/verify/email`: Email verification.
- `POST /api/v1/auth/send-otp`: Request phone OTP.
- `POST /api/v1/auth/verify-otp`: Verify phone OTP & login.
- `POST /api/v1/auth/login`: Email password login.
- `POST /api/v1/auth/refresh`: Rotate refresh token.
- `POST /api/v1/auth/logout`: Revoke session.
- `GET /api/v1/auth/me`: Fetch authenticated user profile.
- `PATCH /api/v1/auth/me`: Update profile name.

### Document Management (`/api/v1/documents`)
- `POST /api/v1/documents/upload`: Upload file (`.pdf`, `.docx`, `.txt`, `.md`).
- `GET /api/v1/documents`: List user's documents.
- `GET /api/v1/documents/{id}`: Document details.
- `DELETE /api/v1/documents/{id}`: Delete document and vector chunks.

### Persistent Conversations (`/api/v1/conversations`)
- `GET /api/v1/conversations`: List user conversations.
- `POST /api/v1/conversations`: Create conversation.
- `GET /api/v1/conversations/{id}`: Get conversation history.
- `PATCH /api/v1/conversations/{id}`: Rename conversation.
- `DELETE /api/v1/conversations/{id}`: Delete conversation.

### Chat Completion (`/api/v1/chat`)
- `POST /api/v1/chat`: Multi-turn RAG chat completion with vector retrieval, citations, and Groq reasoning.

---

## 🔒 Security & Data Isolation
- **Authorization**: Derived entirely on the server side from validated JWT tokens.
- **Tenant Isolation**: Every query accessing documents, conversations, or vector embeddings enforces `user_id` filtering.
- **Password Security**: Passwords are salted and hashed using `bcrypt` (12 rounds).
- **Token Security**: Refresh tokens and email verification tokens are stored as SHA-256 hashes in the database.

---

## 📄 Documentation Links
- [Architecture & Codebase Audit](file:///docs/NEXAMIND_ARCHITECTURE_AUDIT.md)
- [Authentication Documentation](file:///docs/AUTHENTICATION.md)
- [Database Schema & Migrations](file:///docs/DATABASE.md)
- [Security & Tenant Isolation](file:///docs/SECURITY.md)
- [API Reference](file:///docs/API.md)
- [Migration Guide](file:///docs/MIGRATION.md)

---

## 📄 License
MIT License.

---

## 🐳 Production Deployment (Docker)

1. `cp .env.example .env` and set: `GROQ_API_KEY`, a strong `SECRET_KEY` (`python -c "import secrets;print(secrets.token_urlsafe(48))"`), `POSTGRES_PASSWORD`, real `CORS_ORIGINS`.
2. For production set `ENVIRONMENT=production`, `SEED_DEMO_DATA=false`, `EMAIL_PROVIDER=smtp` (+ SMTP_*), `SMS_PROVIDER=twilio` (+ TWILIO_*). The app **refuses to start** in production with insecure defaults (weak key, dev providers, demo seed, SQLite).
3. `docker compose up -d --build` — builds the React app (multi-stage), starts PostgreSQL, applies Alembic migrations, and serves UI + API on port 8000.
4. Put a TLS reverse proxy (Caddy/nginx/Cloud load balancer) in front; the app trusts `X-Forwarded-For` for rate limiting.

Notes: rate limiting is in-memory (single instance); ChromaDB and uploaded files live on volumes (`chroma_data`, `document_data`) — back them up.

### Deploy on Render
1. Push this project to a Git repo (GitHub/GitLab). `.env` is git-ignored — never commit it.
2. Render dashboard → **New + → Blueprint** → select the repo (uses `render.yaml`: Docker web service + PostgreSQL + 5 GB persistent disk).
3. Fill the `sync: false` secrets: `GROQ_API_KEY`, `CORS_ORIGINS` (your `https://….onrender.com` URL), SMTP_* and TWILIO_*.
4. Deploy. Render provides HTTPS, so the app is installable on phones (Add to Home Screen / Install).
