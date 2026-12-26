"""One hospital must never see another's data, even if a query forgets its filter."""

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import Role
from app.modules.models import AuditLog, StaffAssignment, User
from tests.conftest import Place, as_role, error_code, limit_to, new_client, session_token

HOSPITAL_TABLES = """
    SELECT c.relname, c.relrowsecurity,
           (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid)
    FROM pg_class c
    JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'hospital_id' AND NOT a.attisdropped
    WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace
"""


def test_every_hospital_table_has_row_level_security(owner: Session) -> None:
    rows = owner.execute(text(HOSPITAL_TABLES)).all()
    assert len(rows) >= 10
    assert [name for name, enabled, policies in rows if not enabled or policies == 0] == []


def test_the_app_role_cannot_go_around_row_level_security(app_db: Session) -> None:
    row = app_db.execute(
        text("SELECT current_user, rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user")
    ).one()
    assert tuple(row) == ("dprs_app", False, False)
    owned = app_db.scalar(text("SELECT count(*) FROM pg_tables WHERE tableowner = current_user"))
    assert owned == 0


def test_without_a_chosen_hospital_nothing_is_visible(
    owner: Session, app_db: Session, places: dict[str, Place]
) -> None:
    for table, *_ in owner.execute(text(HOSPITAL_TABLES)).all():
        assert app_db.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
    assert app_db.scalar(text("SELECT count(*) FROM hospitals")) == 0


def test_a_query_without_a_filter_still_sees_one_hospital(
    app_db: Session, here: Place, elsewhere: Place
) -> None:
    limit_to(app_db, here.id)
    assert set(app_db.scalars(select(User.hospital_id))) == {here.id}
    other = elsewhere.staff[Role.DOCTOR].id
    assert app_db.scalar(select(User).where(User.id == other)) is None


def test_a_row_cannot_be_written_into_another_hospital(
    app_db: Session, here: Place, elsewhere: Place
) -> None:
    limit_to(app_db, here.id)
    app_db.add(
        AuditLog(hospital_id=elsewhere.id, actor_type="system", action="x", outcome="success")
    )
    with pytest.raises(DBAPIError, match="row-level security"):
        app_db.flush()


def test_links_between_hospitals_are_impossible_even_for_the_owner(
    owner: Session, here: Place, elsewhere: Place
) -> None:
    ward = owner.scalar(text("SELECT id FROM wards WHERE hospital_id = :h"), {"h": elsewhere.id})
    owner.add(StaffAssignment(hospital_id=here.id, user_id=here.staff[Role.NURSE].id, ward_id=ward))
    with pytest.raises(IntegrityError, match="fk_staff_assignments_ward"):
        owner.flush()


def test_a_session_does_not_work_for_another_hospital(
    owner: Session, here: Place, elsewhere: Place
) -> None:
    real = session_token(as_role(owner, here, Role.ADMIN))
    forged = f"{elsewhere.id.hex}.{real.split('.', 1)[1]}"
    client = new_client()
    client.cookies.set("__Host-dprs_session", forged)
    response = client.get("/api/v1/dashboards/admin")
    assert (response.status_code, error_code(response)) == (401, "not_signed_in")


def test_admin_pages_show_only_their_own_hospital(
    owner: Session, here: Place, elsewhere: Place
) -> None:
    as_role(owner, elsewhere, Role.NURSE).get("/api/v1/dashboards/doctor")  # leaves a record there
    admin = as_role(owner, here, Role.ADMIN)
    counts = admin.get("/api/v1/dashboards/admin").json()
    assert (counts["departments"], counts["wards"], counts["beds"]) == (1, 1, 1)
    page = admin.get("/api/v1/audit-logs", params={"limit": 100}).json()
    shown = {item["id"] for item in page["items"]}
    query = select(AuditLog.id).where(AuditLog.hospital_id == elsewhere.id)
    theirs = {str(i) for i in owner.scalars(query)}
    assert theirs
    assert shown.isdisjoint(theirs)


def test_staff_see_only_their_own_ward_and_department(
    owner: Session, here: Place, elsewhere: Place
) -> None:
    nurse = as_role(owner, here, Role.NURSE).get("/api/v1/dashboards/nurse").json()
    assert nurse == {"my_wards": [{"name": "Ward HOSP_A", "beds": 1}]}
    doctor = as_role(owner, elsewhere, Role.DOCTOR).get("/api/v1/dashboards/doctor").json()
    assert doctor == {"my_departments": ["Medicine HOSP_B"]}
