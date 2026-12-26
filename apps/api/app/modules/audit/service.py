"""Writing to the audit log."""

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Literal
from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog

Outcome = Literal["success", "failure", "denied"]


@dataclass(frozen=True)
class RequestInfo:
    """Where a request came from."""

    ip: IPv4Address | IPv6Address | None
    device: str | None
    request_id: str

    @classmethod
    def of(cls, request: Request) -> RequestInfo:
        # The proxy always sets X-Real-IP itself, and the API cannot be reached without it.
        raw = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
        try:
            ip = ip_address(raw)
        except ValueError:
            ip = None
        device = request.headers.get("user-agent", "")[:200] or None
        return cls(ip=ip, device=device, request_id=request.state.request_id)


def record(
    db: Session,
    info: RequestInfo,
    hospital_id: UUID,
    action: str,
    *,
    outcome: Outcome = "success",
    user_id: UUID | None = None,
    actor_patient_id: UUID | None = None,
    role: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    patient_id: UUID | None = None,
    reason: str | None = None,
) -> None:
    """Adds one row in the caller's transaction, so an action and its record succeed together."""
    actor_type = "staff" if user_id else "patient" if actor_patient_id else "anonymous"
    db.add(
        AuditLog(
            hospital_id=hospital_id,
            actor_type=actor_type,
            actor_user_id=user_id,
            actor_patient_id=actor_patient_id,
            active_role=role,
            action=action,
            outcome=outcome,
            resource_type=resource_type,
            resource_id=resource_id,
            patient_id=patient_id,
            reason=reason,
            ip=info.ip,
            device=info.device,
            request_id=info.request_id,
        )
    )
    db.flush()
