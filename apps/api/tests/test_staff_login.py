from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.access import SESSION_COOKIE
from app.core.config import get_settings
from app.core.permissions import Role
from app.modules.auth.router import STEP_COOKIE
from app.modules.models import AuditLog, LoginSession, User, UserRole
from tests.conftest import (
    PASSWORD,
    Person,
    Place,
    audit_rows,
    error_code,
    make_user,
    new_client,
    session_token,
    signed_in,
)

LOGIN = "/api/v1/auth/login"
CODE = "/api/v1/auth/login/code"
SETUP = "/api/v1/auth/login/two-step-setup"
ME = "/api/v1/auth/me"


def try_login(client: TestClient, username: str, password: str = PASSWORD):
    return client.post(LOGIN, json={"username": username, "password": password})


def code_for(person: Person, steps: int = 0) -> str:
    assert person.totp_secret
    return pyotp.TOTP(person.totp_secret).at(datetime.now(UTC) + timedelta(seconds=30 * steps))


def wrong_code_for(person: Person) -> str:
    valid = {code_for(person, n) for n in (-2, -1, 0, 1, 2)}
    return next(c for c in (str(n) * 6 for n in range(6)) if c not in valid)


# --- Password -------------------------------------------------------------------------------


def test_one_role_logs_in_and_gets_a_protected_cookie(
    owner: Session, here: Place, client: TestClient
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    response = try_login(client, nurse.username.upper())  # capital letters do not matter
    assert response.json() == {"next": "done"}
    cookie = next(c for c in response.headers.get_list("set-cookie") if SESSION_COOKIE in c)
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert part in cookie
    assert "Domain" not in cookie

    me = client.get(ME).json()
    assert (me["active_role"], me["locked"], me["kind"]) == ("nurse", False, "staff")
    assert audit_rows(owner, nurse, "login")[0].outcome == "success"


def test_the_token_itself_is_not_stored(owner: Session, here: Place, client: TestClient) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    try_login(client, nurse.username)
    stored = owner.scalars(select(LoginSession).where(LoginSession.user_id == nurse.id)).one()
    assert session_token(client).encode() not in stored.token_hash
    assert len(stored.token_hash) == 32


def test_wrong_password_and_unknown_user_look_the_same(
    owner: Session, here: Place, client: TestClient
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    wrong = try_login(client, nurse.username, "not it")
    unknown = try_login(client, "nobody.here", "not it")
    for response in (wrong, unknown):
        assert response.status_code == 401
        assert error_code(response) == "invalid_credentials"
        response.json()["error"].pop("request_id")
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_a_typed_username_is_never_stored(owner: Session, here: Place, client: TestClient) -> None:
    try_login(client, "my-secret-password", "oops")
    row = owner.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).one()
    assert (row.action, row.outcome, row.actor_type) == ("login.password", "failure", "anonymous")
    assert "my-secret-password" not in str(vars(row))


def test_five_wrong_passwords_lock_the_account(
    owner: Session, here: Place, client: TestClient
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    for _ in range(5):
        assert try_login(client, nurse.username, "wrong").status_code == 401
    refused = try_login(client, nurse.username)  # now the right password
    assert (refused.status_code, error_code(refused)) == (401, "invalid_credentials")
    assert len(audit_rows(owner, nurse, "account.locked")) == 1

    owner.execute(update(User).where(User.id == nurse.id).values(locked_until=datetime.now(UTC)))
    owner.commit()
    assert try_login(client, nurse.username).json() == {"next": "done"}


def test_guessing_does_not_make_a_lock_last_longer(
    owner: Session, here: Place, client: TestClient
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    for _ in range(5):
        try_login(client, nurse.username, "wrong")
    query = select(User.locked_until, User.failed_login_count).where(User.id == nurse.id)
    before = owner.execute(query).one()
    owner.rollback()
    for _ in range(6):
        try_login(client, nurse.username, "wrong")
    assert owner.execute(query).one() == before


def test_a_disabled_user_cannot_log_in_and_loses_open_sessions(
    owner: Session, here: Place, client: TestClient
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    open_session = signed_in(owner, nurse, Role.NURSE)
    owner.execute(update(User).where(User.id == nurse.id).values(is_active=False))
    owner.commit()
    assert try_login(client, nurse.username).status_code == 401
    assert open_session.get(ME).status_code == 401


def test_too_many_logins_from_one_address_are_stopped(here: Place, client: TestClient) -> None:
    limit = get_settings().login_per_ip_per_minute
    answers = [try_login(client, f"guess.{n}") for n in range(limit + 1)]
    assert {a.status_code for a in answers[:-1]} == {401}
    assert answers[-1].status_code == 429
    assert 0 < int(answers[-1].headers["retry-after"]) <= 60


def test_login_stops_safely_when_redis_is_down(
    here: Place, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from redis import Redis
    from redis.backoff import NoBackoff
    from redis.retry import Retry

    from app.core import ratelimit

    dead = Redis(host="127.0.0.1", port=1, retry=Retry(NoBackoff(), 0))
    monkeypatch.setattr(ratelimit, "get_redis", lambda: dead)
    response = try_login(client, "anyone")
    assert (response.status_code, error_code(response)) == (503, "service_unavailable")


# --- Two-step login -------------------------------------------------------------------------


@pytest.mark.parametrize("role", [Role.DOCTOR, Role.ADMIN])
def test_doctors_and_admins_need_a_code(
    owner: Session, here: Place, client: TestClient, role: Role
) -> None:
    person = make_user(owner, here.id, [role])
    assert try_login(client, person.username).json() == {"next": "code"}
    assert SESSION_COOKIE not in client.cookies
    assert client.get(ME).status_code == 401
    assert client.post(CODE, json={"code": code_for(person)}).json() == {"next": "done"}
    assert client.get(ME).json()["active_role"] == role


def test_the_code_is_needed_even_if_the_doctor_role_is_only_one_of_several(
    owner: Session, here: Place, client: TestClient
) -> None:
    person = make_user(owner, here.id, [Role.WARD_BOY, Role.DOCTOR])
    assert try_login(client, person.username).json() == {"next": "code"}


def test_a_code_works_only_once(owner: Session, here: Place) -> None:
    doctor = make_user(owner, here.id, [Role.DOCTOR])
    code = code_for(doctor)
    first, second = new_client(), new_client()
    try_login(first, doctor.username)
    try_login(second, doctor.username)
    assert first.post(CODE, json={"code": code}).status_code == 200
    replay = second.post(CODE, json={"code": code})
    assert (replay.status_code, error_code(replay)) == (401, "invalid_code")


def test_the_same_code_sent_at_the_same_moment_opens_one_session(
    owner: Session, here: Place
) -> None:
    doctor = make_user(owner, here.id, [Role.DOCTOR])
    clients = [new_client() for _ in range(4)]
    for c in clients:
        try_login(c, doctor.username)
    code = code_for(doctor)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda c: c.post(CODE, json={"code": code}).status_code, clients))
    assert sorted(results) == [200, 401, 401, 401]


def test_wrong_codes_count_towards_the_lock(
    owner: Session, here: Place, client: TestClient
) -> None:
    doctor = make_user(owner, here.id, [Role.DOCTOR])
    try_login(client, doctor.username)
    wrong = wrong_code_for(doctor)
    for _ in range(5):
        assert client.post(CODE, json={"code": wrong}).status_code == 401
    assert client.post(CODE, json={"code": code_for(doctor)}).status_code in (401, 429)
    assert len(audit_rows(owner, doctor, "account.locked")) == 1


def test_the_password_alone_does_not_reset_the_failure_count(
    owner: Session, here: Place, client: TestClient
) -> None:
    doctor = make_user(owner, here.id, [Role.DOCTOR])
    wrong = wrong_code_for(doctor)
    for _ in range(4):
        try_login(client, doctor.username)
        client.post(CODE, json={"code": wrong})
    count = owner.scalar(select(User.failed_login_count).where(User.id == doctor.id))
    assert count == 4


def test_a_code_without_the_password_step_is_refused(here: Place, client: TestClient) -> None:
    response = client.post(CODE, json={"code": "123456"})
    assert (response.status_code, error_code(response)) == (401, "login_step_expired")


def test_first_login_sets_up_the_authenticator_app(
    owner: Session, here: Place, client: TestClient
) -> None:
    doctor = make_user(owner, here.id, [Role.DOCTOR], two_step=False)
    assert try_login(client, doctor.username).json() == {"next": "set_up_code"}
    # The normal code page must not be usable to skip the set-up.
    assert client.post(CODE, json={"code": "123456"}).status_code == 401
    setup = client.post(SETUP).json()
    assert setup["qr_image"].startswith("data:image/svg+xml")
    doctor.totp_secret = setup["secret"]
    assert client.post(f"{SETUP}/confirm", json={"code": wrong_code_for(doctor)}).status_code == 401
    response = client.post(f"{SETUP}/confirm", json={"code": code_for(doctor)})
    assert response.json() == {"next": "done"}
    assert client.get(ME).json()["active_role"] == "doctor"

    owner.expire_all()
    stored = owner.get_one(User, doctor.id).totp_secret_encrypted
    assert stored is not None
    assert setup["secret"].encode() not in stored
    assert try_login(new_client(), doctor.username).json() == {"next": "code"}


# --- Requests from elsewhere ----------------------------------------------------------------


@pytest.mark.parametrize("origin", ["https://evil.example", "null", None])
def test_requests_from_other_websites_are_refused(
    owner: Session, here: Place, origin: str | None
) -> None:
    client = signed_in(owner, here.staff[Role.NURSE], Role.NURSE)
    if origin is None:
        del client.headers["Origin"]
    else:
        client.headers["Origin"] = origin
    response = client.post("/api/v1/auth/logout")
    assert (response.status_code, error_code(response)) == (403, "untrusted_origin")


@pytest.mark.parametrize("csrf", ["", "0" * 64])
def test_changes_need_the_csrf_token(owner: Session, here: Place, csrf: str) -> None:
    client = signed_in(owner, here.staff[Role.NURSE], Role.NURSE)
    client.headers["X-CSRF-Token"] = csrf
    response = client.post("/api/v1/auth/logout")
    assert (response.status_code, error_code(response)) == (403, "csrf_failed")


# --- Open sessions --------------------------------------------------------------------------


def test_a_shared_counter_locks_when_idle_and_opens_with_the_password(
    owner: Session, here: Place
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    client = signed_in(owner, nurse, Role.NURSE, idle_seconds=5 * 60 + 5)
    refused = client.get("/api/v1/dashboards/nurse")
    assert (refused.status_code, error_code(refused)) == (423, "session_locked")
    assert client.get(ME).json()["locked"] is True

    unlock = "/api/v1/auth/unlock"
    assert client.post(unlock, json={"password": "wrong"}).status_code == 401
    assert client.get("/api/v1/dashboards/nurse").status_code == 423
    assert client.post(unlock, json={"password": PASSWORD}).status_code == 204
    assert client.get("/api/v1/dashboards/nurse").status_code == 200
    actions = [r.action for r in audit_rows(owner, nurse)]
    assert actions == ["session.locked", "session.unlock", "session.unlock"]


def test_a_doctors_own_computer_stays_open_a_little_longer(owner: Session, here: Place) -> None:
    doctor = here.staff[Role.DOCTOR]
    for minutes, locked in ((6, False), (11, True)):
        client = signed_in(owner, doctor, Role.DOCTOR, idle_seconds=minutes * 60)
        assert client.get(ME).json()["locked"] is locked


def test_guessing_the_password_on_a_locked_screen_ends_the_session(
    owner: Session, here: Place
) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    client = signed_in(owner, nurse, Role.NURSE, idle_seconds=3600)
    client.get(ME)
    for _ in range(5):
        client.post("/api/v1/auth/unlock", json={"password": "wrong"})
    last = client.post("/api/v1/auth/unlock", json={"password": PASSWORD})
    assert (last.status_code, error_code(last)) == (401, "not_signed_in")
    assert client.get(ME).status_code == 401


def test_automatic_refreshes_do_not_keep_a_session_awake(owner: Session, here: Place) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    client = signed_in(owner, nurse, Role.NURSE, idle_seconds=200)
    last_seen = select(LoginSession.last_activity_at).where(LoginSession.user_id == nurse.id)
    before = owner.scalar(last_seen)
    owner.rollback()
    client.get("/api/v1/dashboards/nurse", headers={"X-Background-Refresh": "1"})
    assert owner.scalar(last_seen) == before
    owner.rollback()
    client.post("/api/v1/auth/activity")
    assert owner.scalar(last_seen) > before


def test_a_session_ends_at_its_time_limit(owner: Session, here: Place) -> None:
    nurse = make_user(owner, here.id, [Role.NURSE])
    client = signed_in(owner, nurse, Role.NURSE)
    past = datetime.now(UTC) - timedelta(seconds=1)
    owner.execute(
        update(LoginSession).where(LoginSession.user_id == nurse.id).values(expires_at=past)
    )
    owner.commit()
    assert client.get(ME).status_code == 401


def test_logout_ends_the_session_on_the_server(owner: Session, here: Place) -> None:
    client = signed_in(owner, here.staff[Role.NURSE], Role.NURSE)
    token = session_token(client)
    assert client.post("/api/v1/auth/logout").status_code == 204
    stolen = new_client()
    stolen.cookies.set(SESSION_COOKIE, token)
    assert stolen.get(ME).status_code == 401


# --- Several roles --------------------------------------------------------------------------


def test_a_person_with_two_roles_chooses_one(
    owner: Session, here: Place, client: TestClient
) -> None:
    person = make_user(owner, here.id, [Role.WARD_BOY, Role.RECORDS_OPERATOR])
    try_login(client, person.username)
    me = client.get(ME).json()
    assert (me["active_role"], me["roles"]) == (None, ["records_operator", "ward_boy"])
    early = client.get("/api/v1/dashboards/ward-boy")
    assert (early.status_code, error_code(early)) == (403, "role_not_chosen")

    old_token = session_token(client)
    chosen = client.post(
        "/api/v1/auth/active-role",
        json={"role": "ward_boy"},
        headers={"X-CSRF-Token": me["csrf_token"]},
    )
    assert chosen.status_code == 204
    assert session_token(client) != old_token
    assert client.get("/api/v1/dashboards/ward-boy").status_code == 200
    # Only the active role counts, not every role the person holds.
    assert client.get("/api/v1/dashboards/records-operator").status_code == 403
    old = new_client()
    old.cookies.set(SESSION_COOKIE, old_token)
    assert old.get(ME).status_code == 401


@pytest.mark.parametrize("role", ["admin", "doctor", "patient"])
def test_nobody_can_choose_a_role_they_do_not_have(owner: Session, here: Place, role: str) -> None:
    client = signed_in(owner, here.staff[Role.WARD_BOY], Role.WARD_BOY)
    response = client.post("/api/v1/auth/active-role", json={"role": role})
    assert (response.status_code, error_code(response)) == (403, "not_allowed")
    assert client.get(ME).json()["active_role"] == "ward_boy"


def test_a_removed_role_stops_working_at_once(owner: Session, here: Place) -> None:
    person = make_user(owner, here.id, [Role.WARD_BOY, Role.NURSE])
    client = signed_in(owner, person, Role.NURSE)
    assert client.get("/api/v1/dashboards/nurse").status_code == 200
    owner.execute(
        delete(UserRole).where(UserRole.user_id == person.id, UserRole.role == Role.NURSE)
    )
    owner.commit()
    assert client.get("/api/v1/dashboards/nurse").status_code == 403


def test_the_login_cookie_for_a_step_is_not_a_session(
    owner: Session, here: Place, client: TestClient
) -> None:
    doctor = make_user(owner, here.id, [Role.DOCTOR])
    try_login(client, doctor.username)
    thief = new_client()
    thief.cookies.set(SESSION_COOKIE, client.cookies[STEP_COOKIE])
    assert thief.get(ME).status_code == 401
