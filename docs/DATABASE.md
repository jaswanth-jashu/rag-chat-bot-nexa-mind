# NexaMind — Database Architecture & Schema

## 1. Overview
NexaMind uses **PostgreSQL** (with `psycopg` driver) as the primary relational application database, orchestrated through **SQLAlchemy 2.x** and versioned using **Alembic** migrations. For automated testing (`TESTING=True`), an in-memory SQLite database is used with identical schema constraints.

---

## 2. Relational Schema & Models

```
         ┌───────────────────┐
         │       users       │
         └─────────┬─────────┘
                   │ 1:N
       ┌───────────┼───────────┬───────────┐
       ▼           ▼           ▼           ▼
┌──────────────┐┌─────────────┐┌───────────────┐┌──────────────┐
│user_sessions ││  documents  ││ conversations ││ email_tokens │
└──────────────┘└─────────────┘└───────┬───────┘└──────────────┘
                                       │ 1:N
                                       ▼
                                ┌──────────────┐
                                │   messages   │
                                └──────────────┘
```

### Table Definitions

#### `users`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | String(36) | Primary Key | UUID identifier |
| `email` | String(255) | Unique, Indexed, Nullable | Account email |
| `phone` | String(32) | Unique, Indexed, Nullable | Account phone |
| `password_hash` | String(255) | Nullable | bcrypt password hash |
| `name` | String(120) | Nullable | User display name |
| `avatar_url` | String(500) | Nullable | Profile image URL |
| `role` | String(20) | Not Null, Default 'USER' | USER or ADMIN |
| `status` | String(20) | Not Null, Default 'ACTIVE' | ACTIVE, SUSPENDED, DELETED |
| `email_verified` | Boolean | Not Null, Default False | Email verification status |
| `phone_verified` | Boolean | Not Null, Default False | Phone OTP status |
| `created_at` | DateTime(tz) | Server Default now() | Account creation timestamp |
| `updated_at` | DateTime(tz) | Server Default now() | Last profile update |
| `last_login_at` | DateTime(tz) | Nullable | Last authenticated session |

#### `user_sessions`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | String(36) | Primary Key | Session UUID |
| `user_id` | String(36) | Foreign Key (`users.id`, CASCADE) | Session owner |
| `refresh_token_hash` | String(255) | Unique, Indexed | SHA-256 hash of refresh token |
| `user_agent` | String(500) | Nullable | Client user agent string |
| `ip_address` | String(45) | Nullable | Client IP address |
| `is_revoked` | Boolean | Not Null, Default False | Revocation flag |
| `expires_at` | DateTime(tz) | Not Null | Session expiry timestamp |
| `created_at` | DateTime(tz) | Server Default now() | Session start timestamp |
| `last_used_at` | DateTime(tz) | Server Default now() | Last token rotation timestamp |

#### `documents`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | String(36) | Primary Key | Document record UUID |
| `user_id` | String(36) | Foreign Key (`users.id`, CASCADE) | Document owner |
| `document_id` | String(32) | Indexed | Deterministic SHA-256 content hash |
| `filename` | String(255) | Not Null | Original filename |
| `file_type` | String(20) | Not Null | Extension (`pdf`, `docx`, `txt`, `md`) |
| `size_bytes` | Integer | Not Null, Default 0 | Upload size in bytes |
| `chunk_count` | Integer | Not Null, Default 0 | Number of vector chunks created |
| `storage_path` | String(500) | Not Null | Scoped disk path |
| `is_legacy` | Boolean | Not Null, Default False | Flag for baseline/seed documents |
| `created_at` | DateTime(tz) | Server Default now() | Ingestion timestamp |

#### `conversations`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | String(36) | Primary Key | Conversation session ID |
| `user_id` | String(36) | Foreign Key (`users.id`, CASCADE) | Conversation owner |
| `title` | String(255) | Not Null, Default 'New Conversation' | Thread title |
| `created_at` | DateTime(tz) | Server Default now() | Thread start timestamp |
| `updated_at` | DateTime(tz) | Server Default now() | Last message timestamp |

#### `messages`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | String(36) | Primary Key | Message UUID |
| `conversation_id` | String(36) | Foreign Key (`conversations.id`, CASCADE) | Conversation parent |
| `role` | String(20) | Not Null | `user`, `assistant`, or `system` |
| `content` | Text | Not Null | Message body content |
| `mode` | String(20) | Nullable | `rag`, `general`, or `error` |
| `sources` | JSON | Nullable | Citations and page references |
| `created_at` | DateTime(tz) | Server Default now() | Timestamp |

#### `email_verification_tokens` & `phone_otps`
Store time-limited, attempt-counted verification tokens and cryptographic OTP hashes with automatic expiration checks.

---

## 3. Database Migrations (Alembic)

Alembic configuration is managed in `alembic.ini` and `alembic/env.py`.

To apply migrations against your configured PostgreSQL database:
```bash
alembic upgrade head
```

To create a new schema migration:
```bash
alembic revision --autogenerate -m "describe_changes"
```
