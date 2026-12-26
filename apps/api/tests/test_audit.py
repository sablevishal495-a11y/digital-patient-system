import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.permissions import Role
from app.modules.models import AuditLog
from tests.conftest import Place, as_role, limit_to

CHANGES = ["UPDATE audit_logs SET reason = 'x'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"]


@pytest.mark.parametrize("change", CHANGES)
def test_the_app_cannot_change_the_audit_log(app_db: Session, here: Place, change: str) -> None:
    limit_to(app_db, here.id)
    with pytest.raises(DBAPIError, match="permission denied"):
        app_db.execute(text(change))


@pytest.mark.parametrize("change", CHANGES)
def test_even_the_table_owner_is_stopped(
    owner: Session, app_db: Session, here: Place, change: str
) -> None:
    owner.add(AuditLog(hospital_id=here.id, actor_type="system", action="x", outcome="success"))
    owner.flush()
    with pytest.raises(DBAPIError, match="append-only"):
        owner.execute(text(change))


def test_reading_the_log_is_recorded_and_paged(owner: Session, here: Place) -> None:
    admin = as_role(owner, here, Role.ADMIN)
    for _ in range(6):
        assert admin.get("/api/v1/audit-logs").status_code == 200
    first = admin.get("/api/v1/audit-logs", params={"limit": 3}).json()
    assert [i["action"] for i in first["items"]] == ["audit.view"] * 3
    assert first["items"][0]["actor"] == "Test admin"
    assert first["items"][0]["ip"] == "192.0.2.10"
    second = admin.get(
        "/api/v1/audit-logs", params={"limit": 3, "cursor": first["next_cursor"]}
    ).json()
    ids = [i["id"] for i in first["items"] + second["items"]]
    assert ids == sorted(ids, reverse=True)
    assert len(set(ids)) == 6


def test_the_page_size_is_limited(owner: Session, here: Place) -> None:
    admin = as_role(owner, here, Role.ADMIN)
    assert admin.get("/api/v1/audit-logs", params={"limit": 5000}).status_code == 422


def test_an_action_is_undone_if_it_cannot_be_recorded(
    owner: Session, here: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.audit import service

    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("audit storage is full")

    client = as_role(owner, here, Role.NURSE)
    monkeypatch.setattr(service, "record", broken)
    assert client.post("/api/v1/auth/logout").status_code == 500
    monkeypatch.undo()
    # The logout did not half-happen: the session is still open and can be closed properly.
    assert client.post("/api/v1/auth/logout").status_code == 204


def test_there_are_records_to_protect(owner: Session, here: Place) -> None:
    as_role(owner, here, Role.NURSE).get("/api/v1/dashboards/admin")
    assert (owner.scalar(select(func.count()).select_from(AuditLog)) or 0) > 0
