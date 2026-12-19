# NexaMind — Phase 2 Pre-Flight Audit & Technical Blueprint

**Document Version**: 2.0.0  
**Status**: Pre-Flight Audit Complete (Awaiting User Review & Approval)  
**Target Environment**: FastAPI + PostgreSQL / SQLite + ChromaDB + React 19 / Vite

---

## 1. Executive Summary

Phase 1 established a production-grade foundation: multi-tenant authentication, database-backed user sessions, SHA-256 document deduplication, user-scoped ChromaDB vector retrieval, persistent conversations, and a ChatGPT-inspired React 19 interface.

This **Phase 2 Pre-Flight Audit** systematically inspects the complete end-to-end user experience, error boundaries, mobile responsiveness, and security posture. It defines the technical blueprint required to elevate NexaMind into a polished, resilient, and enterprise-ready AI Knowledge Platform.

---

## 2. Current User-Facing Features

| Feature Area | Current Capabilities | User Touchpoint |
| :--- | :--- | :--- |
| **Authentication** | Email/Password login & registration, Email verification tokens, Phone OTP sign-in, JWT session rotation, Auto-logout on expired refresh tokens. | `AuthScreen.jsx` |
| **Conversation Management** | Create new chat thread, auto-persist multi-turn messages, inline conversation title renaming, delete conversation thread, load past conversations. | Sidebar (`App.jsx`) |
| **Document Management** | Drag-and-drop & file upload (`.pdf`, `.docx`, `.txt`, `.md`), client & server-side validation (10MB limit), chunk count display, document deletion with vector cleanup. | Sidebar (`App.jsx`) |
| **Chat & Reasoning** | Dual-mode reasoning (Document-Grounded RAG vs. General AI Fallback), Markdown rendering, copyable fenced code snippets, deduplicated source citation badges. | Main Canvas (`App.jsx`) |
| **User Profile** | Display name editing, verified email/phone badges, account status badge, creation date display, sign-out button. | `ProfileModal.jsx` |

---

## 3. Feature Audit Breakdown

### 3.1 Features Already Complete (Phase 1 Validated)
- [x] **Dual Authentication Mechanism**: Email/password authentication and phone number OTP authentication.
- [x] **Database-Backed Session Lifecycle**: Short-lived JWT access tokens (30 min) paired with rotating refresh tokens stored with SHA-256 hashing.
- [x] **User Isolation at Vector Layer**: ChromaDB metadata filtering strictly constrained by authenticated `user_id` (`where={"user_id": user_id}`).
- [x] **Document Ingestion & Parsing**: Multi-format document parser (`.pdf`, `.docx`, `.txt`, `.md`) with SHA-256 content deduplication and physical path scoping (`/data/documents/{user_id}/`).
- [x] **Multi-Turn Contextual Retrieval**: History-aware query contextualization using Groq LLM before vector search.
- [x] **Dual-Mode Response Router**: Automatic routing between factual document context and general knowledge reasoning.
- [x] **CORS & HTTP Security Headers**: Hardened middleware enforcing `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy`.

### 3.2 Features Partially Complete (Requires Phase 2 Polish)
- [~] **Document Viewing / Inspection**: Users can see uploaded document names and chunk counts, but **cannot view, read, download, or preview document contents**.
- [~] **Citation Inspection**: Source pills show filename and page number, but are **not interactive** (clicking does not reveal the cited text passage or reference chunk).
- [~] **Error Handling & Offline States**: Chat errors render a basic markdown error message; however, document/conversation list failures only log to `console.error`. No global offline banner or reconnect toast exists.
- [~] **User Profile Management**: Users can update their display name, but **cannot change passwords, update profile avatars, or link secondary contact methods**.
- [~] **Mobile Experience**: Responsive components exist in markup (`mobile-hamburger-btn`, `sidebar-overlay`), but **lack CSS media query rules** and break on screens narrower than 768px.
- [~] **Confirmation Modals**: Delete actions rely on native browser `window.confirm(...)` and `window.alert(...)` dialogues instead of custom dark-mode dialogs.

### 3.3 Missing Features (To Be Implemented in Phase 2)
- [ ] **Password Reset & Account Recovery Flow**: No `forgot-password` endpoint, token table, or UI screen for users who lose their password.
- [ ] **Document Preview Modal / Drawer**: Ability to view extracted text or preview uploaded files directly within the application.
- [ ] **Interactive Citation Drawer**: Clicking a citation badge opens a drawer/popover displaying the exact excerpt extracted from the vector chunk.
- [ ] **Streaming Chat Responses (SSE)**: Chat completion currently blocks until full completion rather than streaming tokens word-by-word.
- [ ] **Message Actions**: Copy full assistant response, regenerate response, and clear thread.
- [ ] **Conversation Search & Filtering**: In-memory or API filtering to search conversation titles.
- [ ] **Custom In-App Confirmation Dialogs & Toasts**: Non-blocking toast notifications for system alerts, replacing browser `alert()`.
- [ ] **Mobile-Responsive Sidebar & Drawer**: Full touch-friendly sliding drawer navigation for smartphones and tablets.

---

## 4. User Experience (UX) Audit & Problems

### 4.1 Authentication & Onboarding
1. **No Password Reset**: If a user forgets their password, they are permanently locked out. There is no "Forgot Password?" link on the Sign In form.
2. **Ambiguous Phone OTP Screen**: The "Phone OTP" tab doesn't explain that entering a new number automatically provisions a new account.
3. **Session Expiration Jarring Transition**: When a session expires, the UI abruptly swaps to the sign-in form without an informational banner like *"Your session expired for your security. Please sign in again."*

### 4.2 Conversation Management
1. **Primitive Browser Dialogues**: Deleting a conversation triggers `window.confirm("Are you sure you want to delete this conversation?")` and `alert("Failed...")`. This freezes mobile browsers and feels outdated.
2. **Missing Date Grouping**: Conversations are displayed in a flat list without chronological separators (e.g., *Today*, *Yesterday*, *Previous 7 Days*).
3. **No Empty-Chat Cleanup**: Switching to "New Chat" sets an empty canvas, but if no message is sent, the state remains ambiguous.

### 4.3 Document Management
1. **No Document Viewer**: When a user clicks an uploaded document card in the sidebar, nothing happens. Users cannot review what was indexed or check parsing accuracy.
2. **Ephemeral Upload Badges**: The status badge disappears after 4 seconds. If an upload fails due to an invalid format or corrupted file, the user may miss the error message.
3. **Seed / Protected Document Confusion**: The demo document shows a "Protected" badge, but provides no tooltip explaining why it cannot be deleted.

### 4.4 Chat & Citation Inspection
1. **Non-Interactive Citations**: Citations appear as static pills (`📄 handbook.pdf — Page 3`). Users expect to click a citation to inspect the excerpt that justified the model's answer.
2. **No Message Copy or Regeneration**: While code blocks have a copy button, the overall assistant response cannot be copied with one click, nor can a turn be regenerated.
3. **Absence of Token Streaming**: Long AI completions can take 3–6 seconds to arrive in a single block. Users experience a blank canvas with only a bouncing dot indicator.

### 4.5 Mobile Layout & Responsiveness
1. **Missing Media Queries in `App.css`**: Zero `@media` query rules are declared in `frontend/src/App.css`.
2. **Unstyled Mobile Controls**: The classes `.mobile-hamburger-btn`, `.mobile-close-btn`, and `.sidebar-overlay` are rendered in JSX but have no corresponding styles in CSS.
3. **Viewport Compression**: On screens < 768px, the 280px sidebar compresses the main chat canvas to less than 150px rather than collapsing off-canvas.

---

## 5. Security & Edge-Case Audit

### 5.1 Authentication & Authorization
| Checkpoint | Status | Assessment & Remediation |
| :--- | :--- | :--- |
| **JWT Storage** | ⚠️ Notice | Stored in `localStorage`. Standard for SPAs, but vulnerable to XSS if scripts are injected. Recommendation: Keep access tokens in memory / secure storage with CSRF protection. |
| **Phone OTP Suspended Check** | 🔴 Vulnerability | `verify_phone_otp` did not verify `user.status == UserStatus.ACTIVE`. A suspended phone user could authenticate via OTP. Must enforce `user.status` check before session creation. |
| **Login Rate Limiting** | ⚠️ Warning | Rate limiting exists for phone OTPs, but `POST /api/v1/auth/login` lacks rate limiting, leaving it exposed to credential stuffing attacks. |
| **Session Invalidation on Password Change** | ⚠️ Gap | Password reset / change should revoke all active `UserSession` records for that user. |

### 5.2 Multi-Tenant Data Isolation
- **ChromaDB Vector Isolation**: `retrieve_documents` enforces `where={"user_id": user_id}`. User A cannot access User B's vector embeddings.
- **Physical Document Storage**: Isolated under `data/documents/{user_id}/`. Filename sanitization blocks path traversal attacks (`../`).
- **IDOR Protection**: All document and conversation queries explicitly filter on `user_id = current_user.id`.

### 5.3 Error Boundary & Offline Behavior
- **Backend Offline**: If `127.0.0.1:8000` is unreachable, `api.js` throws a `Network error connecting to backend`. Chat renders an error bubble, but the document list and conversation list fail silently.
- **Groq API Outage / Rate Limit**: Caught by `try...except` in `chat.py` and returns `503 Service Unavailable`.
- **Corrupt File Uploads**: Rejected cleanly by format and parsing validators, but temporary files must be cleaned up if ingestion fails.

---

## 6. Required Backend Changes

### 6.1 Database Schema Additions (Alembic Migration)
1. **Password Reset Token Table (`password_reset_tokens`)**:
   ```python
   class PasswordResetToken(Base):
       __tablename__ = "password_reset_tokens"
       id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
       user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
       token_hash: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
       is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
       expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
       created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
   ```

### 6.2 New & Updated API Endpoints
1. **Password Reset Endpoints (`/api/v1/auth`)**:
   - `POST /api/v1/auth/forgot-password`: Generates a time-limited reset token and sends a recovery email.
   - `POST /api/v1/auth/reset-password`: Validates the reset token, updates password hash, and revokes all active sessions.
2. **Profile & Security Endpoints (`/api/v1/auth/me`)**:
   - `POST /api/v1/auth/change-password`: Allows authenticated users to change their password by supplying current and new passwords.
3. **Document Content & Preview Endpoint (`/api/v1/documents`)**:
   - `GET /api/v1/documents/{document_id}/content`: Returns document metadata along with parsed text preview chunks for inspection.
4. **Citation Chunk Detail Endpoint (`/api/v1/documents`)**:
   - `GET /api/v1/documents/{document_id}/chunks/{chunk_id}`: Fetches the exact text snippet and metadata for a citation.
5. **Streaming Chat Endpoint (`/api/v1/chat/stream`)**:
   - `POST /api/v1/chat/stream`: Server-Sent Events (SSE) streaming tokens in real time from Groq (`openai/gpt-oss-120b`).

### 6.3 Security Hardening
- Enforce `user.status == UserStatus.ACTIVE` inside `verify_phone_otp`.
- Add rate limiting to `POST /api/v1/auth/login`.

---

## 7. Required Frontend Changes

### 7.1 Architecture & Design System
1. **Mobile-First Responsive Layout (`App.css`)**:
   - Add media queries (`@media (max-width: 768px)`):
     - Transform sidebar into an off-canvas drawer (`transform: translateX(-100%)`).
     - Open drawer when `.open` class is toggled.
     - Add dark backdrop overlay (`.sidebar-overlay`).
     - Display hamburger button on mobile; hide it on desktop (`display: none`).
2. **Custom Modal & Toast System**:
   - Replace native browser `alert()` and `confirm()` with themed in-app dialogs (`ConfirmDialog.jsx`, `Toast.jsx`).

### 7.2 Component Enhancements
1. **Auth Screen (`AuthScreen.jsx`)**:
   - Add "Forgot Password?" link on login form.
   - Add Password Reset Tab (`reset_password`) supporting token validation and new password entry.
2. **Document Viewer Modal (`DocumentViewerModal.jsx`)**:
   - Clicking a document card opens a drawer showing document metadata, full text content, and chunk boundaries.
3. **Citation Popover / Drawer (`CitationDrawer.jsx`)**:
   - Clicking a citation badge (`📄 handbook.pdf — Page 3`) opens a popover revealing the exact referenced passage.
4. **Chat Canvas Enhancements (`App.jsx`)**:
   - Copy assistant message button.
   - Regenerate last answer button.
   - Server connectivity indicator (showing 🟢 Online / 🔴 Disconnected).
5. **Profile Modal (`ProfileModal.jsx`)**:
   - Add Change Password form.
   - Add Account Deletion / Deactivation request option.

---

## 8. Database Migration Plan

To support password reset and account security in Phase 2:
1. Generate Alembic migration: `alembic revision -m "create_password_reset_tokens_table"`.
2. Apply migration cleanly to both SQLite (`nexamind.db`) and PostgreSQL.
3. Verify backward compatibility with existing user and session rows.

---

## 9. Potential Breaking Changes & Mitigations

| Potential Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **New Password Reset Table** | Database schema change | Safe additive Alembic migration. No existing tables or columns modified. |
| **Streaming Chat Endpoint** | Existing clients expect JSON payload | Keep `POST /api/v1/chat` intact; introduce `POST /api/v1/chat/stream` as an opt-in endpoint. |
| **Mobile Drawer Transformation** | May affect desktop sidebar styling | Scoped strictly within `@media (max-width: 768px)` queries. Desktop styling remains identical. |

---

## 10. Recommended Implementation Order for Phase 2

```mermaid
graph TD
    A[Step 1: Security & Auth Hardening] --> B[Step 2: Password Reset & Account Recovery]
    B --> C[Step 3: Responsive Mobile Layout & CSS Refactor]
    C --> D[Step 4: Document Preview & Interactive Citations]
    D --> E[Step 5: Modern In-App Modals & Toast System]
    E --> F[Step 6: Chat Streaming & Message Actions]
    F --> G[Step 7: Verification & Full Regression Testing]
```

1. **Step 1 — Security & Auth Hardening**:
   - Add status check to `verify_phone_otp`.
   - Add login rate limiting and brute-force mitigation.
2. **Step 2 — Password Reset & Account Recovery**:
   - Alembic migration for `password_reset_tokens`.
   - Backend `/forgot-password` and `/reset-password` endpoints.
   - Frontend forgot password UI tab.
3. **Step 3 — Responsive Mobile Layout & CSS Refactor**:
   - Implement `@media (max-width: 768px)` in `App.css`.
   - Style `.mobile-hamburger-btn`, `.mobile-close-btn`, and `.sidebar-overlay`.
   - Optimize touch targets and input heights for mobile browsers.
4. **Step 4 — Document Preview & Interactive Citations**:
   - Backend `GET /documents/{id}/content` endpoint.
   - Frontend `DocumentViewerModal` and interactive citation popovers.
5. **Step 5 — In-App Modals & Notification System**:
   - Replace `window.confirm` and `window.alert` with custom themed UI dialogs.
   - Add global server connectivity monitoring banner.
6. **Step 6 — Chat Streaming & Message Controls**:
   - Implement SSE token streaming from Groq.
   - Add copy-response and regenerate buttons.
7. **Step 7 — Verification & Automated Regression**:
   - Add pytest tests for password reset, document preview, and security checks.
   - Validate desktop and mobile interfaces across screen viewports.

---

## 11. Phase 2 Acceptance Criteria

Phase 2 will be deemed complete and production-ready when:

1. **Authentication**: Users can register, verify email, log in via password or phone OTP, reset forgotten passwords, and rotate sessions seamlessly.
2. **User Isolation**: User A cannot view, preview, or query User B's documents, vector chunks, or conversations.
3. **Document Inspection**: Users can click any uploaded document in the sidebar to view its extracted text and chunk breakdown.
4. **Citation Interactivity**: Clicking a source citation badge displays the exact vector chunk excerpt used by the AI model.
5. **Mobile Responsiveness**: NexaMind functions cleanly on smartphone (375px+), tablet (768px+), and desktop (1280px+) screens without broken layouts or horizontal overflow.
6. **Zero Browser Alerts**: All actions (delete conversation, delete document, errors, notifications) utilize polished in-app dark-mode dialogs.
7. **Test Coverage**: All existing 12 tests plus new Phase 2 test suites pass with 100% success rate.
