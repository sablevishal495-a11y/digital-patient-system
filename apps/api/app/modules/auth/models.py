from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, HospitalOwned


class PatientAccount(HospitalOwned, Base):
    """A patient's own login. The PIN is set in person at the counter."""

    __tablename__ = "patient_accounts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_patient_accounts_patient",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "pin_set_by"],
            ["users.hospital_id", "users.id"],
            name="fk_patient_accounts_pin_set_by",
        ),
        UniqueConstraint("hospital_id", "patient_id", name="uq_patient_accounts_patient"),
        UniqueConstraint("hospital_id", "id", name="uq_patient_accounts_hospital_id"),
    )

    patient_id: Mapped[UUID]
    pin_hash: Mapped[str]
    pin_set_at: Mapped[datetime] = mapped_column(server_default=func.now())
    pin_set_by: Mapped[UUID | None]
    failed_pin_count: Mapped[int] = mapped_column(server_default=text("0"))
    last_failed_at: Mapped[datetime | None]
    locked_until: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class LoginSession(HospitalOwned, Base):
    __tablename__ = "sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "user_id"], ["users.hospital_id", "users.id"], name="fk_sessions_user"
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_account_id"],
            ["patient_accounts.hospital_id", "patient_accounts.id"],
            name="fk_sessions_patient_account",
        ),
        UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
        Index("ix_sessions_hospital_user", "hospital_id", "user_id"),
    )

    user_id: Mapped[UUID | None]
    patient_account_id: Mapped[UUID | None]
    token_hash: Mapped[bytes]
    active_role: Mapped[str | None]
    last_activity_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    locked_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
    revoked_reason: Mapped[str | None]
    ip: Mapped[IPv4Address | IPv6Address | None] = mapped_column(INET)
    device: Mapped[str | None]
