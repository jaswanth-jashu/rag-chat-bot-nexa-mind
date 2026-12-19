# NexaMind — Security & Data Isolation Architecture

## 1. Multi-Tenant Authorization Principles

NexaMind strictly enforces server-side authorization:
1. **Never Trust Frontend Identity**: User identity is derived strictly from validated JWT tokens (`sub` claim), never from request parameters, query strings, or body properties.
2. **Insecure Direct Object Reference (IDOR) Protection**: Every query accessing user-owned resources (`Document`, `Conversation`, `Message`) explicitly scopes the query with `filter(Model.user_id == current_user.id)`. Requests attempting to access other users' entities return 404/403.
3. **ChromaDB Tenant Isolation**:
   - Every indexed chunk carries a `user_id` metadata tag.
   - Retrieval operations enforce `collection.query(..., where={"user_id": user_id})`.
   - Chunks belonging to User A are physically invisible to User B's vector searches.
   - Deletions enforce `where={"$and": [{"document_id": document_id}, {"user_id": user_id}]}`.
4. **Filesystem Isolation**:
   - Uploaded documents are saved in user-scoped folders: `data/documents/{user_id}/{document_id}_{clean_name}`.
   - Uploaded filenames are sanitized (`sanitize_filename`) to neutralize path traversal (`../`) attacks.

---

## 2. Cryptographic Security Practices

- **Password Hashing**: Plaintext passwords are never stored. Passwords are salted and hashed using `bcrypt` with 12 computational cost rounds.
- **Refresh & Verification Token Hashing**: Refresh tokens and email verification tokens are stored as SHA-256 hashes in the database. Compromising the database does not yield active plaintext tokens.
- **OTP Security**:
  - Generated using cryptographically secure random number generator (`secrets.randbelow`).
  - Hashed using phone-specific salting.
  - Rate-limited to prevent brute-force (max 5 attempts per code, max 5 OTP requests per 15 minutes per phone).
  - Single-use and time-limited (10-minute default lifetime).
  - OTPs are **never** returned in API responses or production logs.

---

## 3. HTTP Hardening & Headers

FastAPI middleware attaches standard security response headers:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- Configurable CORS origin whitelist (`CORS_ORIGINS`).
