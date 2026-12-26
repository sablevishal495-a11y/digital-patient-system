"""Settings, errors, logs, headers, migrations and sample data."""

import json
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher, extract_parameters
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.permissions import Role
from app.core.security import (
    decrypt,
    encrypt,
    hash_secret,
    verify_secret,
)
from app.main import app, create_app
from app.modules.models import Patient, User
from app.seed import seed
from tests.conftest import Place, as_role, error_code, new_client

ROOT = Path(__file__).parent.parent
SECRETS = {"secret_key": "ab" * 32, "field_encryption_key": "cd" * 32}


def test_the_models_match_the_migrated_database(owner_engine: Engine) -> None:
    command.check(Config(str(ROOT / "alembic.ini")))


def test_the_saved_api_description_is_up_to_date() -> None:
    """The web app's types are generated from this file."""
    saved = json.loads((ROOT / "openapi.json").read_text(encoding="utf-8"))
    assert saved == create_app().openapi(), "run: python -m app.cli openapi openapi.json"


def test_health_and_public_config(client: TestClient) -> None:
    assert client.get("/api/v1/health/live").json() == {"status": "ok"}
    assert client.get("/api/v1/health/ready").json() == {"status": "ok"}
    config = client.get("/api/v1/public/config").json()
    assert config == {"hospital_name": "Test Hospital HOSP_A", "pilot_mode": False}


def test_every_answer_has_security_headers_and_a_request_id(client: TestClient) -> None:
    for path in ("/api/v1/health/live", "/api/v1/auth/me", "/nowhere"):
        headers = client.get(path).headers
        assert len(headers["x-request-id"]) == 32
        assert headers["cache-control"] == "no-store"
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in headers["content-security-policy"]


def test_errors_have_one_shape(client: TestClient) -> None:
    response = client.get("/api/v1/nowhere")
    assert response.status_code == 404
    error = response.json()["error"]
    assert set(error) == {"code", "message", "request_id"}
    assert error["request_id"] == response.headers["x-request-id"]


def test_a_rejected_form_does_not_repeat_what_was_typed(client: TestClient) -> None:
    body = {"username": "x" * 65, "password": "hunter2-secret", "extra": "9876543210"}
    response = client.post("/api/v1/auth/login", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == ["extra", "username"]
    for typed in ("hunter2-secret", "xxxx", "9876543210"):
        assert typed not in response.text


def test_a_crash_shows_and_logs_no_personal_data(
    owner: Session,
    here: Place,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def crash(*_: object) -> None:
        raise RuntimeError("Asha Patil 9876543210 has diabetes")

    monkeypatch.setattr("app.modules.dashboards.router._departments", crash)
    client = as_role(owner, here, Role.WARD_BOY)
    create_app()  # points the log at the captured output
    response = client.get("/api/v1/dashboards/ward-boy", params={"q": "Asha"})
    assert (response.status_code, error_code(response)) == (500, "server_error")
    logged = capsys.readouterr().out
    assert '"error": "RuntimeError"' in logged
    assert '/dashboards/ward-boy"' in logged
    for private in ("Asha", "9876543210", "diabetes"):
        assert private not in response.text
        assert private not in logged


def test_api_docs_exist_only_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    assert new_client().get("/api/v1/openapi.json").status_code == 404
    assert app.openapi_url is None


def test_pilot_mode_refuses_unsafe_settings() -> None:
    base = {"database_url": "x", "redis_url": "x", **SECRETS}
    with pytest.raises(ValidationError, match="https"):
        Settings(**base, pilot_mode=True, app_origin="http://localhost:8080")
    with pytest.raises(ValidationError, match="OTP sender"):
        Settings(**base, pilot_mode=True, app_origin="https://records.example")


@pytest.mark.parametrize("bad", ["", "changeme", "zz" * 32, "ab" * 16])
def test_weak_keys_are_refused_without_showing_them(bad: str) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings(database_url="x", redis_url="x", secret_key=bad, field_encryption_key="cd" * 32)
    if bad:
        assert bad not in str(caught.value)


def test_passwords_use_argon2id_at_the_recommended_cost() -> None:
    assert hash_secret("x").startswith("$argon2id$")
    real = Settings.model_fields
    cost = (
        real["argon2_time_cost"].default,
        real["argon2_memory_kib"].default,
        real["argon2_parallelism"].default,
    )
    recommended = extract_parameters(PasswordHasher().hash("x"))
    assert cost == (recommended.time_cost, recommended.memory_cost, recommended.parallelism)
    assert verify_secret(None, "x") is False


def test_an_encrypted_value_cannot_be_moved_to_another_person(here: Place) -> None:
    doctor, nurse = here.staff[Role.DOCTOR].id, here.staff[Role.NURSE].id
    stored = encrypt("SECRET", doctor)
    assert decrypt(stored, doctor) == "SECRET"
    with pytest.raises(InvalidTag):
        decrypt(stored, nurse)


def test_age_is_worked_out_from_birth_date_or_estimate() -> None:
    born = Patient(date_of_birth=date(1980, 12, 27))
    assert born.age_on(date(2026, 12, 26)) == 45
    assert born.age_on(date(2026, 12, 27)) == 46
    guessed = Patient(estimated_age_years=60, estimated_age_recorded_on=date(2024, 1, 1))
    assert guessed.age_on(date(2026, 1, 1)) == 62


def test_sample_data_is_marked_safe_to_repeat_and_can_log_in(
    owner: Session, tmp_path: Path
) -> None:
    assert "ready" in seed(owner, "SEEDTEST", tmp_path)
    assert "already" in seed(owner, "SEEDTEST", tmp_path)
    data = json.loads((tmp_path / "demo-credentials.json").read_text(encoding="utf-8"))
    assert {r for s in data["staff"] for r in s["roles"]} == set(Role) - {Role.PATIENT}
    people = data["staff"] + data["patients"]
    assert all(p["name"].startswith("SAMPLE ") for p in people)
    assert all(p["phone"].startswith("00000") for p in data["patients"])
    assert data["patients"][0]["phone"] == data["patients"][1]["phone"], "a shared family phone"
    for entry in data["staff"]:
        user = owner.scalars(select(User).where(User.username == entry["username"])).one()
        assert verify_secret(user.password_hash, entry["password"])
    owner.rollback()
