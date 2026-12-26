from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.core.access import Principal, require
from app.core.db import Db
from app.modules.audit import service
from app.modules.audit.models import AuditLog
from app.modules.patients.models import Patient
from app.modules.users.models import User

router = APIRouter(prefix="/audit-logs", tags=["audit"])


class AuditEntry(BaseModel):
    id: UUID
    occurred_at: datetime
    actor_type: str
    actor: str | None
    role: str | None
    action: str
    outcome: str
    resource_type: str | None
    resource_id: str | None
    reason: str | None
    ip: str | None
    request_id: str | None


class AuditPage(BaseModel):
    items: list[AuditEntry]
    next_cursor: UUID | None


@router.get("")
def list_audit_logs(
    principal: Annotated[Principal, require("audit.view")],
    request: Request,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: UUID | None = None,
) -> AuditPage:
    """Newest first. IDs are time-ordered, so the last ID is the cursor for the next page."""
    query = (
        select(AuditLog, User.display_name, Patient.public_id)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .outerjoin(Patient, Patient.id == AuditLog.actor_patient_id)
        .where(AuditLog.hospital_id == principal.hospital_id)
        .order_by(AuditLog.id.desc())
        .limit(limit + 1)
    )
    if cursor:
        query = query.where(AuditLog.id < cursor)
    rows = db.execute(query).all()
    items = [
        AuditEntry(
            id=row.id,
            occurred_at=row.occurred_at,
            actor_type=row.actor_type,
            actor=staff_name or public_id,
            role=row.active_role,
            action=row.action,
            outcome=row.outcome,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            reason=row.reason,
            ip=str(row.ip) if row.ip else None,
            request_id=row.request_id,
        )
        for row, staff_name, public_id in rows[:limit]
    ]
    # Reading the log is itself recorded.
    service.record(
        db,
        service.RequestInfo.of(request),
        principal.hospital_id,
        "audit.view",
        user_id=principal.user_id,
        role=principal.active_role,
    )
    return AuditPage(items=items, next_cursor=items[-1].id if len(rows) > limit else None)
