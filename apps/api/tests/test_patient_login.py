"""Families share phones, so the one-time code proves the phone and the PIN proves the person."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.permissions import Role
from app.modules.auth.service import normalise_phone
from app.modules.models import PatientAccount
from tests.conftest import (
    Person,
    Place,
    Sent,
    audit_rows,
    error_code,
    make_patient,
    new_client,
    signed_in,
)

OTP = "/api/v1/auth/patient/otp"
LOGIN = "/api/v1/auth/patient/login"
OWN = "/api/v1/dashboards/patient"


@pytest.fixture
def family(owner: Session, here: Place, request: pytest.FixtureRequest) -> tuple[Person, Person]:
    """Two people on one phone. Each test gets its own number."""
    phone = f"+9100000{abs(hash(request.node.name)) % 100000:05d}"
    return (
        make_patient(owner, here.id, phone, "111222"),
        make_patient(owner, here.id, phone, "333444"),
    )


def ask_for_code(client: TestClient, sent: Sent, phone: str) -> str:
    response = client.post(OTP, json={"phone": phone})
    assert (response.status_code, response.json()) == (202, {"next": "otp_and_pin"})
    return sent.codes[-1][1]


def other(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def test_the_pin_opens_only_the_matching_profile(
    owner: Session, family: tuple[Person, Person], sent: Sent
) -> None:
    for person in family:
        client = new_client()
        code = ask_for_code(client, sent, person.phone)
        assert client.post(LOGIN, json={"otp": code, "pin": person.pin}).json() == {"next": "done"}
        me = client.get("/api/v1/auth/me").json()
        assert (me["kind"], me["roles"], me["active_role"]) == ("patient", ["patient"], "patient")
        shown = client.get(OWN).json()
        owner.expire_all()
        account = owner.get_one(PatientAccount, person.account_id)
        assert account.patient_id == person.id
        assert shown["full_name"] == me["display_name"]
        assert audit_rows(owner, person, "login")
    names = {audit_rows(owner, p, "login")[0].patient_id for p in family}
    assert names == {family[0].id, family[1].id}


@pytest.mark.parametrize("case", ["wrong code", "wrong pin", "both wrong"])
def test_code_and_pin_are_both_needed_and_the_error_does_not_say_which(
    family: tuple[Person, Person], sent: Sent, client: TestClient, case: str
) -> None:
    code = ask_for_code(client, sent, family[0].phone)
    otp = code if case == "wrong pin" else other(code)
    pin = family[0].pin if case == "wrong code" else "999999"
    response = client.post(LOGIN, json={"otp": otp, "pin": pin})
    assert (response.status_code, error_code(response)) == (401, "invalid_otp_or_pin")
    assert client.get(OWN).status_code == 401


def test_an_unknown_phone_gets_the_same_answer_but_no_message(
    here: Place, sent: Sent, client: TestClient
) -> None:
    response = client.post(OTP, json={"phone": "0000088888"})
    assert (response.status_code, response.json()) == (202, {"next": "otp_and_pin"})
    assert sent.codes == []


def test_a_phone_at_another_hospital_does_not_work_here(
    owner: Session, elsewhere: Place, sent: Sent, client: TestClient
) -> None:
    make_patient(owner, elsewhere.id, "+910000077777", "555666")
    client.post(OTP, json={"phone": "0000077777"})
    assert sent.codes == []


def test_a_code_works_only_once(
    family: tuple[Person, Person], sent: Sent, client: TestClient
) -> None:
    code = ask_for_code(client, sent, family[0].phone)
    step = client.cookies["__Host-dprs_step"]
    body = {"otp": code, "pin": family[0].pin}
    assert client.post(LOGIN, json=body).status_code == 200
    again = new_client()
    again.cookies.set("__Host-dprs_step", step)
    response = again.post(LOGIN, json=body)
    assert (response.status_code, error_code(response)) == (401, "login_step_expired")


def test_only_five_tries_per_code(
    family: tuple[Person, Person], sent: Sent, client: TestClient
) -> None:
    code = ask_for_code(client, sent, family[0].phone)
    for _ in range(5):
        assert client.post(LOGIN, json={"otp": other(code), "pin": "999999"}).status_code == 401
    last = client.post(LOGIN, json={"otp": code, "pin": family[0].pin})
    assert last.status_code == 429


def test_only_three_codes_per_phone(
    family: tuple[Person, Person], sent: Sent, client: TestClient
) -> None:
    for _ in range(3):
        ask_for_code(client, sent, family[0].phone)
    assert client.post(OTP, json={"phone": family[0].phone}).status_code == 429
    assert len(sent.codes) == 3


def test_a_relative_with_the_phone_cannot_keep_guessing_pins(
    owner: Session, family: tuple[Person, Person], sent: Sent
) -> None:
    for _ in range(2):
        client = new_client()
        code = ask_for_code(client, sent, family[0].phone)
        for _ in range(5):
            assert client.post(LOGIN, json={"otp": code, "pin": "999999"}).status_code == 401
    client = new_client()
    code = ask_for_code(client, sent, family[0].phone)
    right = {"otp": code, "pin": family[0].pin}
    assert client.post(LOGIN, json=right).status_code == 401, "ten wrong PINs must lock"

    owner.execute(
        update(PatientAccount)
        .where(PatientAccount.id == family[0].account_id)
        .values(locked_until=datetime.now(UTC) - timedelta(seconds=1))
    )
    owner.commit()
    assert client.post(LOGIN, json=right).status_code == 200


def test_old_pin_mistakes_are_forgotten_after_a_day(
    owner: Session, family: tuple[Person, Person], sent: Sent, client: TestClient
) -> None:
    ids = [p.account_id for p in family]
    owner.execute(
        update(PatientAccount)
        .where(PatientAccount.id.in_(ids))
        .values(failed_pin_count=9, last_failed_at=datetime.now(UTC) - timedelta(hours=25))
    )
    owner.commit()
    code = ask_for_code(client, sent, family[0].phone)
    client.post(LOGIN, json={"otp": code, "pin": "999999"})
    counts = owner.scalars(
        select(PatientAccount.failed_pin_count).where(PatientAccount.id.in_(ids))
    )
    assert list(counts) == [1, 1]


def test_an_idle_patient_is_logged_out(owner: Session, family: tuple[Person, Person]) -> None:
    client = signed_in(owner, family[0], Role.PATIENT, idle_seconds=10 * 60 + 5)
    assert client.get(OWN).status_code == 401
    assert audit_rows(owner, family[0], "session.expired")


def test_a_patient_cannot_become_staff(owner: Session, family: tuple[Person, Person]) -> None:
    client = signed_in(owner, family[0], Role.PATIENT)
    assert client.post("/api/v1/auth/active-role", json={"role": "doctor"}).status_code == 403


@pytest.mark.parametrize(
    "typed", ["9876543210", "+91 98765 43210", "09876543210", "919876543210", "98765-43210"]
)
def test_common_ways_to_write_a_phone_number(typed: str) -> None:
    assert normalise_phone(typed) == "+919876543210"


@pytest.mark.parametrize(
    "typed", ["12345", "1234567890", "98765432101234", "phone", "+1 5551234567"]
)
def test_other_phone_numbers_are_refused(typed: str) -> None:
    with pytest.raises(AppError):
        normalise_phone(typed)
