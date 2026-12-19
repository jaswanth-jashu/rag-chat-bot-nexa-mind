from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import (
    RegisterEmailRequest,
    VerifyEmailRequest,
    ResendVerificationRequest,
    RegisterPhoneRequest,
    VerifyPhoneRequest,
    LoginEmailRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    SendOTPRequest,
    VerifyOTPRequest,
    RefreshTokenRequest,
    TokenResponse,
    MessageResponse
)
from app.schemas.user import UserResponse, UserProfileUpdate
from app.services.auth import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/register/email", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register_email(
    request: RegisterEmailRequest,
    db: Session = Depends(get_db)
):
    """
    Registers a new account using email and password.
    Dispatches an email verification token.
    """
    user, token = auth_service.register_email(
        db=db,
        email=request.email,
        password=request.password,
        name=request.name
    )
    is_dev = settings.ENVIRONMENT != "production" or settings.EMAIL_PROVIDER == "development"
    dev_msg = f" [Dev Token: {token}]" if is_dev else ""
    return MessageResponse(
        message=f"Registration initiated for '{user.email}'. Please check your email to verify your account.{dev_msg}",
        dev_token=token if is_dev else None
    )


@router.post("/verify/email", response_model=MessageResponse)
def verify_email(
    request: VerifyEmailRequest,
    db: Session = Depends(get_db)
):
    """
    Verifies email address using the received verification token.
    """
    auth_service.verify_email(
        db=db,
        email=request.email,
        token=request.token
    )
    return MessageResponse(
        message="Email successfully verified! You can now log in to your account."
    )


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(
    request: ResendVerificationRequest,
    db: Session = Depends(get_db)
):
    """
    Dispatches a fresh email verification token to a registered unverified user.
    """
    user, token = auth_service.resend_email_verification(
        db=db,
        email=request.email
    )
    is_dev = settings.ENVIRONMENT != "production" or settings.EMAIL_PROVIDER == "development"
    dev_msg = f" [Dev Token: {token}]" if is_dev else ""
    return MessageResponse(
        message=f"A fresh verification token has been sent to '{user.email}'.{dev_msg}",
        dev_token=token if is_dev else None
    )


@router.post("/register/phone", response_model=MessageResponse)
def register_phone(
    request: RegisterPhoneRequest,
    db: Session = Depends(get_db)
):
    """
    Initiates phone-based registration/login by sending an OTP.
    """
    otp_record, otp_code = auth_service.request_phone_otp(
        db=db,
        phone=request.phone,
        name=request.name
    )
    is_dev = settings.ENVIRONMENT != "production" or settings.SMS_PROVIDER == "development"
    dev_msg = f" [Dev Code: {otp_code}]" if is_dev else ""
    return MessageResponse(
        message=f"Verification code sent to {request.phone}.{dev_msg}",
        dev_code=otp_code if is_dev else None
    )


@router.post("/verify/phone", response_model=TokenResponse)
def verify_phone(
    request: VerifyPhoneRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """
    Verifies phone OTP and logs user in, returning session tokens.
    """
    user_agent = req.headers.get("user-agent")
    ip = req.client.host if req.client else None

    user, token_response = auth_service.verify_phone_otp(
        db=db,
        phone=request.phone,
        otp=request.otp,
        user_agent=user_agent,
        ip_address=ip
    )
    return token_response


@router.post("/send-otp", response_model=MessageResponse)
def send_otp(
    request: SendOTPRequest,
    db: Session = Depends(get_db)
):
    """
    Requests a one-time password (OTP) via SMS for authentication.
    """
    otp_record, otp_code = auth_service.request_phone_otp(
        db=db,
        phone=request.phone
    )
    is_dev = settings.ENVIRONMENT != "production" or settings.SMS_PROVIDER == "development"
    dev_msg = f" [Dev Code: {otp_code}]" if is_dev else ""
    return MessageResponse(
        message=f"Verification code sent to {request.phone}.{dev_msg}",
        dev_code=otp_code if is_dev else None
    )



@router.post("/verify-otp", response_model=TokenResponse)
def verify_otp(
    request: VerifyOTPRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """
    Verifies OTP and issues authenticated session tokens.
    """
    user_agent = req.headers.get("user-agent")
    ip = req.client.host if req.client else None

    user, token_response = auth_service.verify_phone_otp(
        db=db,
        phone=request.phone,
        otp=request.otp,
        user_agent=user_agent,
        ip_address=ip
    )
    return token_response


@router.post("/login", response_model=TokenResponse)
def login(
    request: LoginEmailRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """
    Authenticates email and password. Returns JWT access token and refresh token.
    """
    user_agent = req.headers.get("user-agent")
    ip = req.client.host if req.client else None

    return auth_service.login_email(
        db=db,
        email=request.email,
        password=request.password,
        user_agent=user_agent,
        ip_address=ip
    )


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    """
    Issues a time-limited password reset token and dispatches it via the configured email provider.
    """
    user, token = auth_service.forgot_password(db=db, email=request.email)
    is_dev = settings.ENVIRONMENT != "production" or settings.EMAIL_PROVIDER == "development"
    dev_msg = f" [Dev Token: {token}]" if is_dev else ""
    return MessageResponse(
        message=f"If an account exists for '{user.email}', a password reset link has been sent.{dev_msg}",
        dev_token=token if is_dev else None
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    """
    Validates a password reset token, updates the user's password, and revokes active sessions.
    """
    auth_service.reset_password(
        db=db,
        email=request.email,
        token=request.token,
        new_password=request.new_password
    )
    return MessageResponse(
        message="Password reset successful. Please sign in with your new password."
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    request: RefreshTokenRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """
    Rotates refresh token and issues a fresh JWT access token.
    """
    user_agent = req.headers.get("user-agent")
    ip = req.client.host if req.client else None

    return auth_service.refresh_session(
        db=db,
        refresh_token=request.refresh_token,
        user_agent=user_agent,
        ip_address=ip
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """
    Revokes the current session refresh token.
    """
    auth_service.logout_session(db=db, refresh_token=request.refresh_token)
    return MessageResponse(message="Successfully logged out.")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """
    Retrieves the currently authenticated user's profile.
    """
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    update_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates the authenticated user's profile name and avatar.
    """
    if update_data.name is not None:
        current_user.name = update_data.name.strip()
    if update_data.avatar_url is not None:
        current_user.avatar_url = update_data.avatar_url.strip()

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)
