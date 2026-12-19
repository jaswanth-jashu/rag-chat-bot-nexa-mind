# NexaMind — Authentication Architecture & Flows

## 1. Overview
NexaMind features a dual-method authentication system supporting both **Email Verification** and **Phone Number OTP**, backed by short-lived **JWT Access Tokens** (15–30 min expiry) and persistent **Database Refresh Tokens** for stateful session management.

---

## 2. Authentication Methods

### Method A: Email Registration & Verification Flow
```
User
  │
  ├─► POST /api/v1/auth/register/email (email, password, name)
  │     └─► Creates pending User (email_verified=False)
  │     └─► Hashes password using bcrypt (12 rounds)
  │     └─► Generates secure random verification token (SHA-256 stored)
  │     └─► Dispatches verification email via configured EmailProvider
  │
  ├─► POST /api/v1/auth/verify/email (email, token)
  │     └─► Validates token hash and checks expiration (24h default)
  │     └─► Sets email_verified=True, marks token as used
  │
  └─► POST /api/v1/auth/login (email, password)
        └─► Rejects unverified emails (403 Forbidden)
        └─► Issues JWT access token + refresh token
```

### Method B: Phone Registration & OTP Flow
```
User
  │
  ├─► POST /api/v1/auth/send-otp (phone)
  │     └─► Enforces rate-limiting (max 5 requests per 15 min per phone)
  │     └─► Generates 6-digit cryptographic OTP
  │     └─► Hashes OTP with phone salt (never stored in plaintext)
  │     └─► Dispatches code via SMSProvider (Twilio or dev logger)
  │
  └─► POST /api/v1/auth/verify-otp (phone, otp)
        └─► Verifies expiration (10 min default)
        └─► Checks and increments attempts (max 5 attempts before invalidation)
        └─► Constant-time hash verification
        └─► Auto-provisions or retrieves user (phone_verified=True)
        └─► Issues JWT access token + refresh token
```

---

## 3. Token & Session Management

- **Access Tokens (JWT)**:
  - Algorithm: `HS256`
  - Lifetime: 30 minutes (configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`)
  - Payload: `{ sub: user_id, role: USER|ADMIN, exp, iat, type: "access" }`
  - Transport: `Authorization: Bearer <token>`
- **Refresh Tokens (Session Rotation)**:
  - Cryptographically random 48-byte URL-safe string.
  - Stored in PostgreSQL `user_sessions` table as a SHA-256 hash.
  - **Token Rotation**: Every call to `POST /api/v1/auth/refresh` revokes the old refresh token and issues a new pair.
  - Supports instant revocation upon `POST /api/v1/auth/logout`.
  - Supports multi-device tracking and remote session revocation.

---

## 4. Provider Abstractions

Provider classes live in `app/core/providers.py`:
- `EmailProvider` (abstract base)
  - `DevelopmentEmailProvider`: Logs tokens cleanly for local dev testing.
  - `SMTPEmailProvider`: Standard SMTP integration for production.
- `SMSProvider` (abstract base)
  - `DevelopmentSMSProvider`: Logs OTPs in dev console.
  - `TwilioSMSProvider`: Production SMS delivery via Twilio API.
