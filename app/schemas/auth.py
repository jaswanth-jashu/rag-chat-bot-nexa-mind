import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.schemas.user import UserResponse


class RegisterEmailRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    name: Optional[str] = Field(None, max_length=120)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean):
            raise ValueError("Invalid email address format.")
        return clean


class VerifyEmailRequest(BaseModel):
    email: str = Field(..., max_length=255)
    token: str = Field(..., min_length=10, max_length=255)


class RegisterPhoneRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=32)
    name: Optional[str] = Field(None, max_length=120)

    @field_validator("phone")
    @classmethod
    def sanitize_phone(cls, v: str) -> str:
        clean = re.sub(r"[^\d+]", "", v.strip())
        if len(clean) < 8:
            raise ValueError("Phone number must contain at least 8 digits.")
        return clean


class VerifyPhoneRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=32)
    otp: str = Field(..., min_length=4, max_length=10)

    @field_validator("phone")
    @classmethod
    def sanitize_phone(cls, v: str) -> str:
        clean = re.sub(r"[^\d+]", "", v.strip())
        return clean


class LoginEmailRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean):
            raise ValueError("Invalid email address format.")
        return clean


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., max_length=255)
    token: str = Field(..., min_length=10, max_length=255)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean):
            raise ValueError("Invalid email address format.")
        return clean

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Z]", v) or not re.search(r"[0-9]", v):
            raise ValueError("Password must include at least one uppercase letter and one number.")
        return v


class SendOTPRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=32)

    @field_validator("phone")
    @classmethod
    def sanitize_phone(cls, v: str) -> str:
        clean = re.sub(r"[^\d+]", "", v.strip())
        if len(clean) < 8:
            raise ValueError("Phone number must contain at least 8 digits.")
        return clean


class VerifyOTPRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=32)
    otp: str = Field(..., min_length=4, max_length=10)

    @field_validator("phone")
    @classmethod
    def sanitize_phone(cls, v: str) -> str:
        clean = re.sub(r"[^\d+]", "", v.strip())
        return clean


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(...)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class ResendVerificationRequest(BaseModel):
    email: str = Field(..., max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean):
            raise ValueError("Invalid email address format.")
        return clean


class MessageResponse(BaseModel):
    message: str
    success: bool = True
    dev_code: Optional[str] = None
    dev_token: Optional[str] = None

