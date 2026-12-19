import abc
import logging
from typing import Optional, Dict, Any, List
from app.core.config import get_settings

logger = logging.getLogger("nexamind.providers")
settings = get_settings()


class EmailProvider(abc.ABC):
    @abc.abstractmethod
    def send_verification_email(
        self,
        to_email: str,
        verification_token: str,
        user_name: Optional[str] = None
    ) -> bool:
        pass


class SMSProvider(abc.ABC):
    @abc.abstractmethod
    def send_otp(self, to_phone: str, otp_code: str) -> bool:
        pass


class DevelopmentEmailProvider(EmailProvider):
    """
    Mock email provider for local development and automated testing.
    Never used in production.
    """
    def __init__(self):
        self.sent_emails: List[Dict[str, Any]] = []

    def send_verification_email(
        self,
        to_email: str,
        verification_token: str,
        user_name: Optional[str] = None
    ) -> bool:
        if settings.ENVIRONMENT == "production":
            raise RuntimeError("DevelopmentEmailProvider cannot be used in a production environment.")

        logger.info(
            f"[DEV EMAIL PROVIDER] Verification email sent to '{to_email}'. "
            f"Token: '{verification_token}'."
        )
        self.sent_emails.append({
            "to": to_email,
            "token": verification_token,
            "user_name": user_name
        })
        return True


class SMTPEmailProvider(EmailProvider):
    """
    Production-ready SMTP email provider.
    Fails safely if SMTP credentials are missing.
    """
    def __init__(self):
        if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
            raise ValueError(
                "SMTPEmailProvider configured but missing required SMTP settings "
                "(SMTP_HOST, SMTP_USER, SMTP_PASSWORD)."
            )

    def send_verification_email(
        self,
        to_email: str,
        verification_token: str,
        user_name: Optional[str] = None
    ) -> bool:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        msg = MIMEMultipart()
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg["Subject"] = "Verify your NexaMind Account"

        body = (
            f"Hello {user_name or 'User'},\n\n"
            f"Thank you for signing up for NexaMind.\n"
            f"Your verification token is: {verification_token}\n\n"
            f"This code will expire in {settings.EMAIL_VERIFY_EXPIRE_HOURS} hours.\n\n"
            f"— The NexaMind Team"
        )
        msg.attach(MIMEText(body, "plain"))

        try:
            if settings.SMTP_PORT == 465:
                server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT)
            else:
                server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
                server.starttls()
            with server:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
            logger.info(f"Verification email successfully sent to {to_email}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email via SMTP to {to_email}: {e}")
            raise


class DevelopmentSMSProvider(SMSProvider):
    """
    Mock SMS provider for local development and automated testing.
    Never used in production.
    """
    def __init__(self):
        self.sent_otps: List[Dict[str, Any]] = []

    def send_otp(self, to_phone: str, otp_code: str) -> bool:
        if settings.ENVIRONMENT == "production":
            raise RuntimeError("DevelopmentSMSProvider cannot be used in a production environment.")

        logger.info(
            f"[DEV SMS PROVIDER] OTP sent to '{to_phone}'. "
            f"Code: '{otp_code}'."
        )
        self.sent_otps.append({
            "to": to_phone,
            "otp": otp_code
        })
        return True


class TwilioSMSProvider(SMSProvider):
    """
    Production SMS provider using Twilio.
    Fails safely if credentials are not configured.
    """
    def __init__(self):
        if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN or not settings.TWILIO_PHONE_NUMBER:
            raise ValueError(
                "TwilioSMSProvider configured but missing required Twilio settings "
                "(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER)."
            )

    def send_otp(self, to_phone: str, otp_code: str) -> bool:
        try:
            from twilio.rest import Client
            client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            message = client.messages.create(
                body=f"Your NexaMind verification code is: {otp_code}. Valid for {settings.OTP_EXPIRE_MINUTES} minutes.",
                from_=settings.TWILIO_PHONE_NUMBER,
                to=to_phone
            )
            logger.info(f"Twilio SMS sent to {to_phone}. SID: {message.sid}")
            return True
        except ImportError:
            raise RuntimeError("Twilio library not installed. Please install 'twilio' package.")
        except Exception as e:
            logger.error(f"Twilio SMS failed to {to_phone}: {e}")
            raise


# Global singletons for active providers
_email_provider: Optional[EmailProvider] = None
_sms_provider: Optional[SMSProvider] = None


def get_email_provider() -> EmailProvider:
    global _email_provider
    if _email_provider is None:
        if settings.EMAIL_PROVIDER == "smtp":
            _email_provider = SMTPEmailProvider()
        else:
            _email_provider = DevelopmentEmailProvider()
    return _email_provider


def get_sms_provider() -> SMSProvider:
    global _sms_provider
    if _sms_provider is None:
        if settings.SMS_PROVIDER == "twilio":
            _sms_provider = TwilioSMSProvider()
        else:
            _sms_provider = DevelopmentSMSProvider()
    return _sms_provider
