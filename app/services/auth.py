import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User, UserRole, UserStatus
from app.models.auth import UserSession, EmailVerificationToken, PhoneOTP, PasswordResetToken
from app.core.security import (
    hash_password,
    verify_password,
    hash_token,
    generate_secure_token,
    generate_otp_code,
    hash_otp,
    verify_otp_hash,
    create_access_token,
    login_rate_limiter,
)
from app.core.providers import get_email_provider, get_sms_provider
from app.schemas.auth import TokenResponse
from app.schemas.user import UserResponse

logger = logging.getLogger("nexamind.auth")
settings = get_settings()


class AuthService:
    def register_email(
        self,
        db: Session,
        email: str,
        password: str,
        name: Optional[str] = None
    ) -> Tuple[User, str]:
        """
        Creates pending user account and sends verification email.
        """
        clean_email = email.strip().lower()
        existing_user = db.query(User).filter(User.email == clean_email).first()

        if existing_user and existing_user.email_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An account with this email address already exists. Please log in."
            )

        if existing_user:
            user = existing_user
            user.password_hash = hash_password(password)
            if name:
                user.name = name
        else:
            user = User(
                email=clean_email,
                password_hash=hash_password(password),
                name=name or clean_email.split("@")[0],
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                email_verified=False
            )
            db.add(user)

        db.flush()

        # Invalidate existing pending tokens
        db.query(EmailVerificationToken).filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.is_used.is_(False)
        ).update({"is_used": True})

        # Generate fresh token
        plain_token = generate_secure_token(32)
        token_record = EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(plain_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.EMAIL_VERIFY_EXPIRE_HOURS)
        )
        db.add(token_record)
        db.commit()
        db.refresh(user)

        # Dispatch email
        email_provider = get_email_provider()
        email_provider.send_verification_email(
            to_email=user.email,
            verification_token=plain_token,
            user_name=user.name
        )

        return user, plain_token

    def verify_email(self, db: Session, email: str, token: str) -> User:
        """
        Verifies token and activates user email.
        """
        clean_email = email.strip().lower()
        user = db.query(User).filter(User.email == clean_email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this email address."
            )

        token_hash_val = hash_token(token.strip())
        token_record = db.query(EmailVerificationToken).filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.token_hash == token_hash_val,
            EmailVerificationToken.is_used.is_(False)
        ).first()

        now = datetime.now(timezone.utc)
        if not token_record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired email verification token."
            )

        # Ensure expiration comparison is timezone-aware
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < now:
            token_record.is_used = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email verification token has expired. Please request a new verification email."
            )

        token_record.is_used = True
        user.email_verified = True
        db.commit()
        db.refresh(user)
        logger.info(f"User email verified successfully: '{user.email}'")
        return user

    def resend_email_verification(self, db: Session, email: str) -> Tuple[User, str]:
        """
        Invalidates existing pending tokens and generates a fresh verification token.
        """
        clean_email = email.strip().lower()
        user = db.query(User).filter(User.email == clean_email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this email address."
            )
        if user.email_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This email address is already verified. Please log in."
            )

        # Invalidate old tokens
        db.query(EmailVerificationToken).filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.is_used.is_(False)
        ).update({"is_used": True})

        plain_token = generate_secure_token(32)
        token_record = EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(plain_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.EMAIL_VERIFY_EXPIRE_HOURS)
        )
        db.add(token_record)
        db.commit()

        email_provider = get_email_provider()
        email_provider.send_verification_email(
            to_email=user.email,
            verification_token=plain_token,
            user_name=user.name
        )
        return user, plain_token

    def request_phone_otp(
        self,
        db: Session,
        phone: str,
        name: Optional[str] = None
    ) -> Tuple[PhoneOTP, str]:
        """
        Generates and sends time-limited OTP for phone registration or login.
        Enforces server-side rate limiting in production.
        """
        clean_phone = phone.strip()
        now = datetime.now(timezone.utc)

        # Rate limiting: Max 5 OTP requests in last 15 minutes (enforced in production)
        if settings.ENVIRONMENT == "production":
            recent_count = db.query(PhoneOTP).filter(
                PhoneOTP.phone == clean_phone,
                PhoneOTP.created_at >= now - timedelta(minutes=15)
            ).count()

            if recent_count >= 5:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many OTP requests for this phone number. Please wait 15 minutes."
                )

        otp_code = generate_otp_code(6)
        hashed = hash_otp(otp_code, salt=clean_phone)

        # Invalidate old active OTPs for this phone
        db.query(PhoneOTP).filter(
            PhoneOTP.phone == clean_phone,
            PhoneOTP.is_verified.is_(False)
        ).update({"is_verified": True})

        otp_record = PhoneOTP(
            phone=clean_phone,
            otp_hash=hashed,
            expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
        )
        db.add(otp_record)
        db.commit()
        db.refresh(otp_record)

        sms_provider = get_sms_provider()
        sms_provider.send_otp(to_phone=clean_phone, otp_code=otp_code)

        return otp_record, otp_code

    def verify_phone_otp(
        self,
        db: Session,
        phone: str,
        otp: str,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> Tuple[User, TokenResponse]:
        """
        Verifies phone OTP, provisions or updates user, and issues authenticated session.
        """
        clean_phone = phone.strip()
        clean_otp = otp.strip()
        now = datetime.now(timezone.utc)

        otp_record = db.query(PhoneOTP).filter(
            PhoneOTP.phone == clean_phone,
            PhoneOTP.is_verified.is_(False)
        ).order_by(PhoneOTP.created_at.desc()).first()

        if not otp_record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No pending verification code found for this phone number."
            )

        expires_at = otp_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < now:
            otp_record.is_verified = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification code has expired. Please request a new code."
            )

        otp_record.attempts += 1
        if otp_record.attempts > settings.MAX_OTP_ATTEMPTS:
            otp_record.is_verified = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum verification attempts exceeded. Please request a new code."
            )

        if not verify_otp_hash(clean_otp, otp_record.otp_hash, salt=clean_phone):
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid verification code. Please check and try again."
            )

        otp_record.is_verified = True

        # Find or create user
        user = db.query(User).filter(User.phone == clean_phone).first()
        if not user:
            user = User(
                phone=clean_phone,
                name=f"User {clean_phone[-4:]}",
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                phone_verified=True
            )
            db.add(user)
            db.flush()
        else:
            user.phone_verified = True

        if user.status != UserStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Account is currently {user.status.value}. Please contact support."
            )

        token_response = self._create_user_session(db, user, user_agent, ip_address)
        return user, token_response

    def login_email(
        self,
        db: Session,
        email: str,
        password: str,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> TokenResponse:
        """
        Authenticates user credentials and returns JWT access token + refresh token.
        """
        clean_email = email.strip().lower()
        ip_key = ip_address or "unknown"
        login_rate_limiter.check_rate_limit(clean_email, ip_key)

        user = db.query(User).filter(User.email == clean_email).first()

        if not user or not user.password_hash:
            login_rate_limiter.record_failed_attempt(clean_email, ip_key)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

        if not verify_password(password, user.password_hash):
            login_rate_limiter.record_failed_attempt(clean_email, ip_key)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

        if not user.email_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Email is not verified. Please check your inbox for the verification token."
            )

        if user.status != UserStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Account is currently {user.status.value}. Please contact support."
            )

        login_rate_limiter.record_successful_login(clean_email, ip_key)
        return self._create_user_session(db, user, user_agent, ip_address)

    def refresh_session(
        self,
        db: Session,
        refresh_token: str,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> TokenResponse:
        """
        Validates refresh token, revokes it (rotation), and issues a fresh token pair.
        """
        token_hash_val = hash_token(refresh_token.strip())
        session = db.query(UserSession).filter(
            UserSession.refresh_token_hash == token_hash_val,
            UserSession.is_revoked.is_(False)
        ).first()

        now = datetime.now(timezone.utc)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked refresh session. Please log in again."
            )

        expires_at = session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at < now:
            session.is_revoked = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has expired. Please log in again."
            )

        # Token Rotation: Revoke previous session
        session.is_revoked = True
        user = session.user

        if user.status != UserStatus.ACTIVE:
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is no longer active."
            )

        return self._create_user_session(db, user, user_agent, ip_address)

    def logout_session(self, db: Session, refresh_token: str) -> bool:
        """
        Revokes a user session by refresh token hash.
        """
        token_hash_val = hash_token(refresh_token.strip())
        session = db.query(UserSession).filter(
            UserSession.refresh_token_hash == token_hash_val
        ).first()

        if session:
            session.is_revoked = True
            db.commit()
            return True
        return False

    def logout_all_sessions(self, db: Session, user_id: str) -> int:
        """
        Revokes all active sessions for a user across all devices.
        """
        count = db.query(UserSession).filter(
            UserSession.user_id == user_id,
            UserSession.is_revoked.is_(False)
        ).update({"is_revoked": True})
        db.commit()
        return count

    def forgot_password(self, db: Session, email: str) -> Tuple[User, str]:
        """
        Generates a hashed password reset token and sends a recovery link through the email provider abstraction.
        """
        clean_email = email.strip().lower()
        user = db.query(User).filter(User.email == clean_email).first()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this email address."
            )

        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.is_used.is_(False)
        ).update({"is_used": True})

        plain_token = generate_secure_token(32)
        reset_token = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(plain_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1)
        )
        db.add(reset_token)
        db.commit()

        email_provider = get_email_provider()
        email_provider.send_verification_email(
            to_email=user.email,
            verification_token=plain_token,
            user_name=user.name
        )
        return user, plain_token

    def reset_password(self, db: Session, email: str, token: str, new_password: str) -> User:
        """
        Validates a reset token, updates the password, and invalidates all active sessions for the user.
        """
        clean_email = email.strip().lower()
        user = db.query(User).filter(User.email == clean_email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this email address."
            )

        token_hash = hash_token(token.strip())
        reset_record = db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.is_used.is_(False)
        ).first()

        if not reset_record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password reset token is expired or already used."
            )

        if reset_record.expires_at.tzinfo is None:
            reset_record.expires_at = reset_record.expires_at.replace(tzinfo=timezone.utc)

        if reset_record.expires_at < datetime.now(timezone.utc):
            reset_record.is_used = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password reset token has expired. Please request a new reset link."
            )

        user.password_hash = hash_password(new_password)
        reset_record.is_used = True
        self.logout_all_sessions(db=db, user_id=user.id)
        db.commit()
        db.refresh(user)
        return user

    def _create_user_session(
        self,
        db: Session,
        user: User,
        user_agent: Optional[str],
        ip_address: Optional[str]
    ) -> TokenResponse:
        """
        Helper to issue access token and persist new refresh session in database.
        """
        now = datetime.now(timezone.utc)
        user.last_login_at = now

        access_token = create_access_token(user_id=user.id, role=user.role.value)
        plain_refresh_token = generate_secure_token(48)

        session_record = UserSession(
            user_id=user.id,
            refresh_token_hash=hash_token(plain_refresh_token),
            user_agent=user_agent[:500] if user_agent else None,
            ip_address=ip_address[:45] if ip_address else None,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            is_revoked=False
        )
        db.add(session_record)
        db.commit()
        db.refresh(user)

        expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        return TokenResponse(
            access_token=access_token,
            refresh_token=plain_refresh_token,
            token_type="bearer",
            expires_in=expires_in,
            user=UserResponse.model_validate(user)
        )


auth_service = AuthService()
