import pytest
from datetime import datetime, timedelta, timezone
from tests.conftest import make_user, auth_header
from app.models.user import User, UserStatus
from app.models.auth import UserSession
from app.core.security import login_rate_limiter


def test_register_and_verify_email_flow(client, test_email_provider):
    email = "newuser@example.com"
    password = "StrongPassword123!"

    # 1. Register with email
    res = client.post("/api/v1/auth/register/email", json={
        "email": email,
        "password": password,
        "name": "New User"
    })
    assert res.status_code == 201
    assert "Registration initiated" in res.json()["message"]

    # Retrieve sent verification token from provider
    assert len(test_email_provider.sent_emails) > 0
    last_email = test_email_provider.sent_emails[-1]
    assert last_email["to"] == email
    token = last_email["token"]

    # 2. Attempt login before verification -> should fail with 403
    res_login_early = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password
    })
    assert res_login_early.status_code == 403
    assert "not verified" in res_login_early.json()["detail"].lower()

    # 3. Verify email with token
    res_verify = client.post("/api/v1/auth/verify/email", json={
        "email": email,
        "token": token
    })
    assert res_verify.status_code == 200
    assert "successfully verified" in res_verify.json()["message"].lower()

    # 4. Login after verification -> should succeed
    res_login = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password
    })
    assert res_login.status_code == 200
    data = res_login.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == email
    assert data["user"]["email_verified"] is True


def test_register_duplicate_verified_email(client, db):
    email = "duplicate@example.com"
    make_user(db, email=email, verified=True)

    res = client.post("/api/v1/auth/register/email", json={
        "email": email,
        "password": "AnyPassword123!",
        "name": "Duplicate"
    })
    assert res.status_code == 400
    assert "already exists" in res.json()["detail"].lower()


def test_login_invalid_credentials(client, db):
    email = "validuser@example.com"
    make_user(db, email=email, password="CorrectPassword123!", verified=True)

    res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "WrongPassword!"
    })
    assert res.status_code == 401
    assert "Invalid email or password" in res.json()["detail"]


def test_phone_otp_registration_and_verification(client, test_sms_provider):
    phone = "+15550199283"

    # 1. Send OTP
    res_send = client.post("/api/v1/auth/send-otp", json={"phone": phone})
    assert res_send.status_code == 200

    assert len(test_sms_provider.sent_otps) > 0
    last_otp_record = test_sms_provider.sent_otps[-1]
    assert last_otp_record["to"] == phone
    otp_code = last_otp_record["otp"]

    # 2. Verify with wrong OTP -> 400
    res_wrong = client.post("/api/v1/auth/verify-otp", json={
        "phone": phone,
        "otp": "000000"
    })
    assert res_wrong.status_code == 400

    # 3. Verify with correct OTP -> 200 + tokens
    res_correct = client.post("/api/v1/auth/verify-otp", json={
        "phone": phone,
        "otp": otp_code
    })
    assert res_correct.status_code == 200
    data = res_correct.json()
    assert "access_token" in data
    assert data["user"]["phone"] == phone
    assert data["user"]["phone_verified"] is True


def test_refresh_token_rotation_and_logout(client, db):
    user = make_user(db, email="refresh_user@example.com", password="Password123!", verified=True)

    # Login to acquire tokens
    res_login = client.post("/api/v1/auth/login", json={
        "email": user.email,
        "password": "Password123!"
    })
    tokens = res_login.json()
    refresh_token_1 = tokens["refresh_token"]

    # 1. Refresh token
    res_refresh = client.post("/api/v1/auth/refresh", json={
        "refresh_token": refresh_token_1
    })
    assert res_refresh.status_code == 200
    new_tokens = res_refresh.json()
    refresh_token_2 = new_tokens["refresh_token"]
    assert refresh_token_2 != refresh_token_1

    # 2. Reuse of old refresh token must be rejected (Token Rotation)
    res_reused = client.post("/api/v1/auth/refresh", json={
        "refresh_token": refresh_token_1
    })
    assert res_reused.status_code == 401

    # 3. Logout
    res_logout = client.post("/api/v1/auth/logout", json={
        "refresh_token": refresh_token_2
    })
    assert res_logout.status_code == 200

    # 4. Attempt to refresh after logout must fail
    res_after_logout = client.post("/api/v1/auth/refresh", json={
        "refresh_token": refresh_token_2
    })
    assert res_after_logout.status_code == 401


def test_unauthorized_endpoints(client):
    # Missing token
    res_me = client.get("/api/v1/auth/me")
    assert res_me.status_code == 401

    # Malformed token
    res_invalid = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid_garbage_token"})
    assert res_invalid.status_code == 401

    # Protected documents endpoint without token
    res_docs = client.get("/api/v1/documents")
    assert res_docs.status_code == 401

    # Protected conversations endpoint without token
    res_convs = client.get("/api/v1/conversations")
    assert res_convs.status_code == 401


def test_resend_email_verification_flow(client, db):
    email = "resend_test@example.com"
    client.post("/api/v1/auth/register/email", json={
        "email": email,
        "password": "ValidPassword123!",
        "name": "Resend Tester"
    })

    # Resend verification
    res_resend = client.post("/api/v1/auth/resend-verification", json={"email": email})
    assert res_resend.status_code == 200
    assert "fresh verification token" in res_resend.json()["message"].lower()
    assert res_resend.json().get("dev_token") is not None

    # Verify using new dev_token
    res_verify = client.post("/api/v1/auth/verify/email", json={
        "email": email,
        "token": res_resend.json()["dev_token"]
    })
    assert res_verify.status_code == 200


def test_dev_otp_returned_in_response(client):
    phone = "+15559876543"
    res = client.post("/api/v1/auth/send-otp", json={"phone": phone})
    assert res.status_code == 200
    data = res.json()
    assert data.get("dev_code") is not None
    assert len(data["dev_code"]) == 6

    # Verify with dev_code
    res_verify = client.post("/api/v1/auth/verify-otp", json={
        "phone": phone,
        "otp": data["dev_code"]
    })
    assert res_verify.status_code == 200


def test_phone_otp_fails_for_suspended_user(client, db):
    phone = "+15550000001"
    user = User(
        phone=phone,
        name="Suspended User",
        status=UserStatus.SUSPENDED,
        phone_verified=False,
        email_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    res_send = client.post("/api/v1/auth/send-otp", json={"phone": phone})
    assert res_send.status_code == 200
    otp_code = res_send.json()["dev_code"]

    res_verify = client.post("/api/v1/auth/verify-otp", json={
        "phone": phone,
        "otp": otp_code
    })
    assert res_verify.status_code == 403
    assert "suspended" in res_verify.json()["detail"].lower()


def test_login_rate_limiting(client, db):
    login_rate_limiter.reset_for_test()
    email = "rate_limit@example.com"
    make_user(db, email=email, password="StrongPassword123!", verified=True)

    for i in range(20):
        res = client.post("/api/v1/auth/login", json={
            "email": email,
            "password": "WrongPassword!"
        })
        if i < 19:
            assert res.status_code == 401

    blocked = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "WrongPassword!"
    })
    assert blocked.status_code == 429
    assert "temporarily locked" in blocked.json()["detail"].lower()


def test_revoked_refresh_token_is_rejected(client, db):
    user = make_user(db, email="revoked_refresh@example.com", password="Password123!", verified=True)
    res_login = client.post("/api/v1/auth/login", json={
        "email": user.email,
        "password": "Password123!"
    })
    refresh_token = res_login.json()["refresh_token"]

    session = db.query(UserSession).filter(UserSession.user_id == user.id).first()
    assert session is not None
    session.is_revoked = True
    db.commit()

    res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert res.status_code == 401
    assert "revoked" in res.json()["detail"].lower() or "invalid" in res.json()["detail"].lower()


def test_expired_refresh_token_is_rejected(client, db):
    user = make_user(db, email="expired_refresh@example.com", password="Password123!", verified=True)
    res_login = client.post("/api/v1/auth/login", json={
        "email": user.email,
        "password": "Password123!"
    })
    refresh_token = res_login.json()["refresh_token"]

    session = db.query(UserSession).filter(UserSession.user_id == user.id).first()
    assert session is not None
    session.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()

    res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert res.status_code == 401
    assert "expired" in res.json()["detail"].lower()


def test_forgot_and_reset_password_flow(client, db, test_email_provider):
    email = "reset_user@example.com"
    password = "OldPassword123!"
    user = make_user(db, email=email, password=password, verified=True)

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200
    assert len(test_email_provider.sent_emails) > 0
    reset_token = test_email_provider.sent_emails[-1]["token"]

    res_reset = client.post("/api/v1/auth/reset-password", json={
        "email": email,
        "token": reset_token,
        "new_password": "NewStrongPassword456!"
    })
    assert res_reset.status_code == 200

    old_login = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password
    })
    assert old_login.status_code == 401

    new_login = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "NewStrongPassword456!"
    })
    assert new_login.status_code == 200

    reused = client.post("/api/v1/auth/reset-password", json={
        "email": email,
        "token": reset_token,
        "new_password": "AnotherPassword789!"
    })
    assert reused.status_code == 400
    assert "expired or already used" in reused.json()["detail"].lower()


def test_password_reset_token_expiration_and_unauthorized_attempt(client, db):
    email = "reset_expired@example.com"
    user = make_user(db, email=email, password="ValidPassword123!", verified=True)

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200
    token = forgot.json()["dev_token"]

    token_record = db.query(__import__("app.models.auth", fromlist=["PasswordResetToken"]).PasswordResetToken).filter_by(user_id=user.id).first()
    assert token_record is not None
    token_record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()

    expired = client.post("/api/v1/auth/reset-password", json={
        "email": email,
        "token": token,
        "new_password": "FreshPassword999!"
    })
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"].lower()

    unauthorized = client.post("/api/v1/auth/reset-password", json={
        "email": "other@example.com",
        "token": token,
        "new_password": "AnywherePassword123!"
    })
    assert unauthorized.status_code in {400, 404}

