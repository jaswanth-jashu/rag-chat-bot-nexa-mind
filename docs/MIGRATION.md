# NexaMind — Migration Guide: Single-User to Multi-User

## 1. Overview
This document describes how existing single-user data (unassigned ChromaDB chunks and `resume.pdf`) is safely migrated into the multi-user architecture without destroying data or leaking baseline documents to newly registered users.

---

## 2. Legacy Data Migration Strategy

In the single-user architecture, ChromaDB chunks and uploaded files lacked an owner:
- In Phase 1, an automatic, idempotent seeding utility (`app/db/seed.py`) executes at application startup:
  1. Ensures the Seed / Demo User account (`demo@nexamind.ai`) exists with `ADMIN` role.
  2. Scans ChromaDB for chunks lacking `user_id` or carrying `document_id in ['legacy', 'legacy_resume', 'resume']`.
  3. Enriches and upserts these chunks with `user_id = seed_user.id` so they remain in ChromaDB.
  4. Copies `data/documents/resume.pdf` into `data/documents/{seed_user.id}/legacy_resume_resume.pdf`.
  5. Creates a `Document` record in PostgreSQL pointing to this file.

### Multi-Tenant Isolation Guarantee:
- Newly registered public users will **never** retrieve `resume.pdf` or see it in their document listings.
- The Seed User account retains ownership of baseline resume vectors, preserving full backward compatibility for regression tests.

---

## 3. Database Migration Instructions (PostgreSQL Setup)

1. **Install PostgreSQL** (locally, or use a cloud managed instance such as Supabase, Neon, or AWS RDS).
2. **Create the Database**:
   ```sql
   CREATE DATABASE nexamind;
   ```
3. **Configure `.env`**:
   ```env
   DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/nexamind
   ```
4. **Apply Alembic Migrations**:
   ```powershell
   .\venv\Scripts\alembic.exe upgrade head
   ```
5. **Verify Readiness**:
   ```powershell
   curl http://localhost:8000/ready
   ```
   Should return:
   ```json
   {
     "status": "ready",
     "database": "connected",
     "vector_chunks": 16,
     "groq_model": "openai/gpt-oss-120b"
   }
   ```
