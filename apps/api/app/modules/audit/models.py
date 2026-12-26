from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, func, text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, hospital_fk


class AuditLog(IdMixin, Base):
    """Append-only. The app's database role may add and read rows, but not change them."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_user_id"],
            ["users.hospital_id", "users.id"],
            name="fk_audit_logs_actor_user",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "actor_patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_audit_logs_actor_patient",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_audit_logs_patient",
        ),
        Index("ix_audit_logs_hospital_id", "hospital_id", text("id DESC")),
        Index("ix_audit_logs_hospital_patient", "hospital_id", "patient_id", text("id DESC")),
    )

    hospital_id: Mapped[UUID] = mapped_column(hospital_fk("audit_logs"))
    occurred_at: Mapped[datetime] = mapped_column(server_default=func.now())
    actor_type: Mapped[str]
    actor_user_id: Mapped[UUID | None]
    actor_patient_id: Mapped[UUID | None]
    active_role: Mapped[str | None]
    action: Mapped[str]
    outcome: Mapped[str]
    resource_type: Mapped[str | None]
    resource_id: Mapped[str | None]
    patient_id: Mapped[UUID | None]
    reason: Mapped[str | None]
    ip: Mapped[IPv4Address | IPv6Address | None] = mapped_column(INET)
    device: Mapped[str | None]
    request_id: Mapped[str | None]
