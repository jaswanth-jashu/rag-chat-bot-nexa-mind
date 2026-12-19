import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import bcrypt
import jwt
from fastapi import HTTPException, status

from app.core.config import get_settings

settings = get_settings()


def hash_password(password: str) -> str:
    """
    Hashes plaintext password using bcrypt with automatic salt generation.
    """
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies plain password against stored bcrypt hash.
    """
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False


def hash_token(token: str) -> str:
    """
    Computes SHA-256 hash for secure storage of refresh and verification tokens.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_secure_token(nbytes: int = 32) -> str:
    """
    Generates a cryptographically strong URL-safe token.
    """
    return secrets.token_urlsafe(nbytes)


def generate_otp_code(digits: int = 6) -> str:
    """
    Generates a cryptographically secure numeric OTP of specified length (default: 6 digits).
    """
    max_val = 10 ** digits
    otp_int = secrets.randbelow(max_val)
    return f"{otp_int:0{digits}d}"


def hash_otp(otp: str, salt: Optional[str] = None) -> str:
    """
    Hashes OTP code using SHA-256 with optional phone-specific salt to prevent rainbow table attacks.
    """
    salt_val = salt or settings.SECRET_KEY
    to_hash = f"{otp}:{salt_val}".encode("utf-8")
    return hashlib.sha256(to_hash).hexdigest()


def verify_otp_hash(plain_otp: str, hashed_otp: str, salt: Optional[str] = None) -> bool:
    """
    Constant-time comparison for verifying OTP hash.
    """
    calculated = hash_otp(plain_otp, salt=salt)
    return secrets.compare_digest(calculated, hashed_otp)


def create_access_token(
    user_id: str,
    role: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Generates a short-lived signed JWT access token.
    """
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": user_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "access"
    }

    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token


def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Decodes and validates a JWT access token.
    Raises jwt.PyJWTError if expired, signature invalid, or malformed.
    """
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM]
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Token is not an access token.")
    return payload


class LoginRateLimiter:
    """
    In-memory rate limiter protecting against brute-force credential stuffing.
    Tracks failed attempts by (IP, email) and enforces backoff lockouts.
    """
    def __init__(self):
        self._failed_attempts: Dict[str, List[datetime]] = {}
        self._lockouts: Dict[str, datetime] = {}

    def _clean_old(self, key: str, window_minutes: int, now: datetime):
        if key in self._failed_attempts:
            cutoff = now - timedelta(minutes=window_minutes)
            self._failed_attempts[key] = [t for t in self._failed_attempts[key] if t > cutoff]
            if not self._failed_attempts[key]:
                del self._failed_attempts[key]

    def check_rate_limit(self, email: str, ip: Optional[str] = None):
        """
        Raises HTTPException(429) if the (IP, email) key is currently locked out.
        """
        now = datetime.now(timezone.utc)
        clean_email = email.strip().lower()
        key = f"{ip or 'noip'}:{clean_email}"

        if key in self._lockouts:
            lockout_until = self._lockouts[key]
            if lockout_until > now:
                remaining_sec = int((lockout_until - now).total_seconds())
                remaining_min = max(1, remaining_sec // 60)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many failed login attempts. Account temporarily locked. Please try again in {remaining_min} minute(s)."
                )
            else:
                del self._lockouts[key]

    def record_failed_attempt(self, email: str, ip: Optional[str] = None, max_attempts_override: Optional[int] = None):
        """
        Records a failed attempt. If limit reached, locks out the key.
        """
        now = datetime.now(timezone.utc)
        clean_email = email.strip().lower()
        key = f"{ip or 'noip'}:{clean_email}"

        is_prod = settings.ENVIRONMENT == "production"
        max_attempts = max_attempts_override or (5 if is_prod else 20)
        lockout_minutes = 15 if is_prod else 2
        window_minutes = 15

        self._clean_old(key, window_minutes, now)
        if key not in self._failed_attempts:
            self._failed_attempts[key] = []
        self._failed_attempts[key].append(now)

        if len(self._failed_attempts[key]) >= max_attempts:
            self._lockouts[key] = now + timedelta(minutes=lockout_minutes)
            self._failed_attempts.pop(key, None)

    def record_successful_login(self, email: str, ip: Optional[str] = None):
        """
        Resets failed attempts upon successful authentication.
        """
        clean_email = email.strip().lower()
        key = f"{ip or 'noip'}:{clean_email}"
        self._failed_attempts.pop(key, None)
        self._lockouts.pop(key, None)

    def reset_for_test(self):
        self._failed_attempts.clear()
        self._lockouts.clear()


login_rate_limiter = LoginRateLimiter()

