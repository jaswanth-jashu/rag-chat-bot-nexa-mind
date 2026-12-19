import os
import pytest

# Ensure testing mode is set before importing app modules
os.environ["TESTING"] = "true"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.user import User, UserRole, UserStatus
from app.core.security import hash_password, create_access_token
from app.core.providers import get_email_provider, get_sms_provider

# Setup dedicated SQLite in-memory test database
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db():
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def test_email_provider():
    return get_email_provider()


@pytest.fixture
def test_sms_provider():
    return get_sms_provider()


def make_user(
    db,
    email: str,
    password: str = "TestPassword123!",
    role: UserRole = UserRole.USER,
    verified: bool = True
) -> User:
    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        name=email.split("@")[0].capitalize(),
        role=role,
        status=UserStatus.ACTIVE,
        email_verified=verified
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_header(user: User) -> dict:
    token = create_access_token(user_id=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}
