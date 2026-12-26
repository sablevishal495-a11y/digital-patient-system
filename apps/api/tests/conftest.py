"""Tests run against a real PostgreSQL and Redis, using the same limited role as the live app."""

import os

# Cheap hashing keeps the tests quick. The real cost is checked in test_security.py.
os.environ.setdefault("ARGON2_TIME_COST", "1")
os.environ.setdefault("ARGON2_MEMORY_KIB", "1024")
os.environ.setdefault("ARGON2_PARALLELISM", "1")

# Tests run in up to four processes at once. Each has its own database and Redis space.
WORKER = int(os.environ.get("PYTEST_XDIST_WORKER", "gw0").removeprefix("gw"))
for name in ("DATABASE_URL", "DATABASE_OWNER_URL", "REDIS_URL"):
    os.environ[name] = os.environ[name].rsplit("/", 1)[0] + (
        f"/{WORKER + 1}" if name == "REDIS_URL" else f"/dprs_test_{WORKER}"
    )

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pyotp
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.orm import Session

from app.core.access import SESSION_COOKIE
from app.core.config import get_settings
from app.core.db import get_engine, set_hospital
from app.core.permissions import Role
from app.core.ratelimit import get_redis
from app.core.security import csrf_token_for, encrypt, hash_secret, new_token, token_hash
from app.main import app
from app.modules.auth.otp_sender import get_otp_sender
from app.modules.models import (
    AuditLog,
    Bed,
    Department,
    Hospital,
    LoginSession,
    Patient,
    PatientAccount,
    StaffAssignment,
    User,
    UserRole,
    Ward,
)

ORIGIN = "https://testserver"
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Engine]:
    engine = create_engine(os.environ["DATABASE_OWNER_URL"])
    assert (engine.url.database or "").startswith("dprs_test_"), (
        "tests must never touch another database"
    )
    with engine.begin() as db:
        db.execute(text("DROP SCHEMA public CASCADE"))
        db.execute(text("CREATE SCHEMA public"))
        db.execute(text("GRANT USAGE ON SCHEMA public TO dprs_app"))
    config = Config(str(Path(__file__).parent.parent / "alembic.ini"))
    command.upgrade(config, "head")
    command.downgrade(config, "base")  # proves that the way back works too
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def owner(owner_engine: Engine) -> Iterator[Session]:
    """Full database rights, for preparing data and looking behind the scenes."""
    with Session(owner_engine, expire_on_commit=False) as db:
        yield db


@pytest.fixture
def app_db(owner_engine: Engine) -> Iterator[Session]:
    """The limited role that the running app uses."""
    with Session(get_engine(), expire_on_commit=False) as db:
        yield db


@pytest.fixture(autouse=True)
def clean_redis() -> None:
    assert get_settings().redis_url.endswith(f"/{WORKER + 1}"), "0 holds the live counters"
    get_redis().flushdb()


@dataclass
class Person:
    id: UUID
    hospital_id: UUID
    username: str = ""
    totp_secret: str | None = None
    account_id: UUID | None = None
    phone: str = ""
    pin: str = ""


@dataclass
class Place:
    id: UUID
    code: str
    staff: dict[Role, Person] = field(default_factory=dict)
    patient: Person | None = None


def make_user(
    db: Session, hospital_id: UUID, roles: list[Role], *, two_step: bool | None = None
) -> Person:
    """A new staff member. Doctors and admins get a working two-step login by default."""
    user = User(
        hospital_id=hospital_id,
        username=f"u{uuid4().hex[:12]}",
        display_name=f"Test {roles[0] if roles else 'nobody'}",
        password_hash=hash_secret(PASSWORD),
    )
    db.add(user)
    db.flush()
    secret = None
    if two_step if two_step is not None else bool({Role.DOCTOR, Role.ADMIN} & set(roles)):
        secret = pyotp.random_base32()
        user.totp_secret_encrypted = encrypt(secret, user.id)
        user.totp_confirmed_at = datetime.now(UTC)
    db.add_all(UserRole(hospital_id=hospital_id, user_id=user.id, role=r) for r in roles)
    db.commit()
    return Person(user.id, hospital_id, username=user.username, totp_secret=secret)


def make_patient(db: Session, hospital_id: UUID, phone: str, pin: str) -> Person:
    count = db.scalar(select(func.count()).select_from(Patient)) or 0
    patient = Patient(
        hospital_id=hospital_id,
        public_id=f"P-{count + 1:06d}",
        full_name=f"Test Patient {count + 1}",
        date_of_birth=date(1980, 1, 15),
        sex="female",
        phone=phone,
    )
    db.add(patient)
    db.flush()
    account = PatientAccount(
        hospital_id=hospital_id, patient_id=patient.id, pin_hash=hash_secret(pin)
    )
    db.add(account)
    db.commit()
    return Person(patient.id, hospital_id, account_id=account.id, phone=phone, pin=pin)


def make_place(db: Session, code: str) -> Place:
    hospital = Hospital(code=code, name=f"Test Hospital {code}")
    db.add(hospital)
    db.flush()
    place = Place(hospital.id, code)
    department = Department(hospital_id=hospital.id, name=f"Medicine {code}")
    ward = Ward(hospital_id=hospital.id, name=f"Ward {code}")
    db.add_all([department, ward])
    db.flush()
    db.add(Bed(hospital_id=hospital.id, ward_id=ward.id, label="01"))
    for role in Role:
        if role is not Role.PATIENT:
            place.staff[role] = make_user(db, hospital.id, [role])
    db.add_all(
        [
            StaffAssignment(
                hospital_id=hospital.id,
                user_id=place.staff[Role.DOCTOR].id,
                department_id=department.id,
            ),
            StaffAssignment(
                hospital_id=hospital.id, user_id=place.staff[Role.NURSE].id, ward_id=ward.id
            ),
        ]
    )
    db.commit()
    place.patient = make_patient(db, hospital.id, "+910000099999", "482915")
    return place


@pytest.fixture(scope="session")
def places(owner_engine: Engine) -> dict[str, Place]:
    with Session(owner_engine, expire_on_commit=False) as db:
        return {"A": make_place(db, "HOSP_A"), "B": make_place(db, "HOSP_B")}


@pytest.fixture
def here(places: dict[str, Place]) -> Place:
    return places["A"]


@pytest.fixture
def elsewhere(places: dict[str, Place]) -> Place:
    return places["B"]


class Sent:
    """Catches one-time codes instead of sending them."""

    def __init__(self) -> None:
        self.codes: list[tuple[str, str]] = []

    def send(self, phone: str, code: str) -> None:
        self.codes.append((phone, code))


@pytest.fixture
def sent() -> Iterator[Sent]:
    box = Sent()
    app.dependency_overrides[get_otp_sender] = lambda: box
    yield box
    app.dependency_overrides.clear()


def new_client() -> TestClient:
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN, "X-Real-IP": "192.0.2.10"})


@pytest.fixture
def client(places: dict[str, Place]) -> TestClient:
    return new_client()


def signed_in(
    db: Session, person: Person, role: Role | None, *, idle_seconds: int = 0
) -> TestClient:
    """A browser with an open session, without going through the login page."""
    token = new_token(person.hospital_id)
    now = datetime.now(UTC)
    db.add(
        LoginSession(
            hospital_id=person.hospital_id,
            user_id=None if person.account_id else person.id,
            patient_account_id=person.account_id,
            token_hash=token_hash(token),
            active_role=role,
            last_activity_at=now - timedelta(seconds=idle_seconds),
            expires_at=now + timedelta(hours=1),
        )
    )
    db.commit()
    client = new_client()
    client.cookies.set(SESSION_COOKIE, token)
    client.headers["X-CSRF-Token"] = csrf_token_for(token)
    return client


def session_token(client: TestClient) -> str:
    return client.cookies[SESSION_COOKIE]


def as_role(db: Session, place: Place, role: Role) -> TestClient:
    person = place.patient if role is Role.PATIENT else place.staff[role]
    assert person is not None
    return signed_in(db, person, role)


def error_code(response: object) -> str:
    return response.json()["error"]["code"]  # type: ignore[attr-defined]


def audit_rows(db: Session, person: Person, action: str | None = None) -> list[AuditLog]:
    db.expire_all()
    column = AuditLog.actor_patient_id if person.account_id else AuditLog.actor_user_id
    query = select(AuditLog).where(column == person.id).order_by(AuditLog.id)
    return list(db.scalars(query.where(AuditLog.action == action) if action else query))


def limit_to(db: Session, hospital_id: UUID) -> Session:
    set_hospital(db, hospital_id)
    return db
