"""Every role against every endpoint, checked against tables typed in by hand from section 3."""

import pytest
from fastapi import FastAPI
from sqlalchemy.orm import Session

from app.core.access import access_rules
from app.core.permissions import GRANTS, NOT_BUILT_YET, Role, Scope, scope_for
from app.main import app
from tests.conftest import Place, as_role, audit_rows, error_code, new_client

WB, RO, DR, NU, MS, PT, AD = (
    Role.WARD_BOY,
    Role.RECORDS_OPERATOR,
    Role.DOCTOR,
    Role.NURSE,
    Role.MEDICAL_STORE,
    Role.PATIENT,
    Role.ADMIN,
)

# Section 3 of the specification. Deliberately NOT built from the code it checks.
SPECIFICATION: dict[str, set[Role]] = {
    "identity.view": {WB, RO, DR, NU, PT, AD},
    "identity.view_basic": {MS},
    "identity.create": {WB},
    "identity.edit": {WB},
    "visit.view": {WB, RO, DR, NU, PT, AD},
    "visit.create": {WB},
    "visit.edit": {WB},
    "visit.update_own": {DR},
    "consent.record": {WB},
    "consent.view_status": {RO, DR, NU, PT, AD},
    "consent.withdraw": {PT},
    "document.view": {RO, DR, NU, PT},
    "document.upload": {RO, DR},
    "document.check": {RO},
    "allergy.view": {DR, NU, MS, PT},
    "allergy.add": {DR, NU},
    "allergy.edit": {DR},
    "allergy.check_from_paper": {RO},
    "clinical.view": {DR, NU, PT},
    "clinical.add": {DR},
    "clinical.edit": {DR},
    "clinical.check_from_paper": {RO},
    "prescription.view": {DR, NU, PT},
    "prescription.view_signed": {MS},
    "prescription.create": {DR},
    "prescription.sign": {DR},
    "prescription.cancel": {DR},
    "prescription.check_from_paper": {RO},
    "dispensing.view": {DR, NU, MS, PT},
    "dispensing.create": {MS},
    "vitals.view": {DR, NU, PT},
    "vitals.create": {NU},
    "access_history.view": {PT},
    "emergency_access.start": {DR},
    "users.manage": {AD},
    "settings.manage": {AD},
    "audit.view": {AD},
    "dashboard.ward_boy": {WB},
    "dashboard.records_operator": {RO},
    "dashboard.doctor": {DR},
    "dashboard.nurse": {NU},
    "dashboard.medical_store": {MS},
    "dashboard.patient": {PT},
    "dashboard.admin": {AD},
}

V1 = "/api/v1"
# Every endpoint must be listed here. Adding one to the app without adding it here fails a test.
ENDPOINTS: dict[tuple[str, str], str | set[Role]] = {
    ("GET", f"{V1}/health/live"): "public",
    ("GET", f"{V1}/health/ready"): "public",
    ("GET", f"{V1}/public/config"): "public",
    ("POST", f"{V1}/auth/login"): "public",
    ("POST", f"{V1}/auth/login/code"): "public",
    ("POST", f"{V1}/auth/login/two-step-setup"): "public",
    ("POST", f"{V1}/auth/login/two-step-setup/confirm"): "public",
    ("POST", f"{V1}/auth/patient/otp"): "public",
    ("POST", f"{V1}/auth/patient/login"): "public",
    ("GET", f"{V1}/auth/me"): "signed_in",
    ("POST", f"{V1}/auth/activity"): "signed_in",
    ("POST", f"{V1}/auth/active-role"): "signed_in",
    ("POST", f"{V1}/auth/unlock"): "signed_in",
    ("POST", f"{V1}/auth/logout"): "signed_in",
    ("GET", f"{V1}/dashboards/ward-boy"): {WB},
    ("GET", f"{V1}/dashboards/records-operator"): {RO},
    ("GET", f"{V1}/dashboards/doctor"): {DR},
    ("GET", f"{V1}/dashboards/nurse"): {NU},
    ("GET", f"{V1}/dashboards/medical-store"): {MS},
    ("GET", f"{V1}/dashboards/patient"): {PT},
    ("GET", f"{V1}/dashboards/admin"): {AD},
    ("GET", f"{V1}/audit-logs"): {AD},
}
PROTECTED = {key: roles for key, roles in ENDPOINTS.items() if isinstance(roles, set)}


def test_the_permission_table_is_exactly_the_specification() -> None:
    built: dict[str, set[Role]] = {}
    for role, grants in GRANTS.items():
        for permission in grants:
            built.setdefault(permission, set()).add(role)
    assert built == SPECIFICATION


def test_every_endpoint_is_listed_with_the_right_kind_of_rule() -> None:
    rules = access_rules(app.routes)
    assert set(rules) == set(ENDPOINTS)
    for key, expected in ENDPOINTS.items():
        kind = expected if isinstance(expected, str) else "permission"
        assert rules[key].kind == kind, key


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("endpoint", sorted(PROTECTED), ids=lambda e: f"{e[0]} {e[1]}")
def test_every_role_against_every_protected_endpoint(
    owner: Session, here: Place, role: Role, endpoint: tuple[str, str]
) -> None:
    method, path = endpoint
    response = as_role(owner, here, role).request(method, path)
    if role in PROTECTED[endpoint]:
        assert response.status_code == 200
    else:
        assert response.status_code == 403
        assert error_code(response) == "not_allowed"
        assert set(response.json()) == {"error"}, "a refusal must carry no data"


@pytest.mark.parametrize(
    "endpoint", sorted(k for k, v in ENDPOINTS.items() if v != "public"), ids=str
)
def test_nothing_protected_opens_without_a_login(here: Place, endpoint: tuple[str, str]) -> None:
    response = new_client().request(*endpoint, json={})
    assert response.status_code == 401
    assert error_code(response) == "not_signed_in"


def test_a_refused_attempt_is_recorded(owner: Session, here: Place) -> None:
    person = here.staff[MS]
    before = len(audit_rows(owner, person, "access.denied"))
    as_role(owner, here, MS).get(f"{V1}/dashboards/doctor")
    rows = audit_rows(owner, person, "access.denied")
    assert len(rows) == before + 1
    assert (rows[-1].outcome, rows[-1].active_role) == ("denied", "medical_store")
    assert rows[-1].resource_id == "dashboard.doctor"


def test_rules_that_need_later_phases_answer_no() -> None:
    assert scope_for(DR, "clinical.view") is None
    assert scope_for(NU, "vitals.create") is None
    assert scope_for(MS, "prescription.view_signed") is None
    assert {Scope.CARE, Scope.ASSIGNED_WARD, Scope.ACTIVE_PRESCRIPTION} <= NOT_BUILT_YET


def test_an_unknown_permission_name_is_a_programming_error() -> None:
    with pytest.raises(ValueError, match="Unknown permission"):
        scope_for(DR, "clinical.veiw")


def test_the_app_refuses_an_endpoint_without_an_access_rule() -> None:
    careless = FastAPI()

    @careless.get("/forgotten")
    def forgotten() -> dict[str, str]:
        return {}

    with pytest.raises(RuntimeError, match="exactly one access rule"):
        access_rules(careless.routes)


def test_each_dashboard_sends_only_its_own_fields(owner: Session, here: Place) -> None:
    def fields(role: Role, name: str) -> set[str]:
        return set(as_role(owner, here, role).get(f"{V1}/dashboards/{name}").json())

    assert fields(WB, "ward-boy") == {"departments"}
    assert fields(RO, "records-operator") == {"departments"}
    assert fields(DR, "doctor") == {"my_departments"}
    assert fields(NU, "nurse") == {"my_wards"}
    assert fields(MS, "medical-store") == set()
    assert fields(PT, "patient") == {"public_id", "full_name", "age_years", "sex"}
    assert fields(AD, "admin") == {"staff_by_role", "departments", "wards", "beds"}
