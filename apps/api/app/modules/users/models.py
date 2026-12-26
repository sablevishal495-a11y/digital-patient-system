from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, ForeignKeyConstraint, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, HospitalOwned, hospital_fk


class User(HospitalOwned, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("hospital_id", "username", name="uq_users_hospital_username"),
        UniqueConstraint("hospital_id", "id", name="uq_users_hospital_id"),
    )

    hospital_id: Mapped[UUID] = mapped_column(hospital_fk("users"))
    username: Mapped[str]
    display_name: Mapped[str]
    password_hash: Mapped[str]
    totp_secret_encrypted: Mapped[bytes | None]
    totp_confirmed_at: Mapped[datetime | None]
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    failed_login_count: Mapped[int] = mapped_column(server_default=text("0"))
    locked_until: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class UserRole(HospitalOwned, Base):
    __tablename__ = "user_roles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "user_id"], ["users.hospital_id", "users.id"], name="fk_user_roles_user"
        ),
        UniqueConstraint("hospital_id", "user_id", "role", name="uq_user_roles_user_role"),
    )

    user_id: Mapped[UUID]
    role: Mapped[str]


class StaffAssignment(HospitalOwned, Base):
    __tablename__ = "staff_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "user_id"],
            ["users.hospital_id", "users.id"],
            name="fk_staff_assignments_user",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "department_id"],
            ["departments.hospital_id", "departments.id"],
            name="fk_staff_assignments_department",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "ward_id"],
            ["wards.hospital_id", "wards.id"],
            name="fk_staff_assignments_ward",
        ),
        UniqueConstraint(
            "hospital_id", "user_id", "department_id", name="uq_staff_assignments_department"
        ),
        UniqueConstraint("hospital_id", "user_id", "ward_id", name="uq_staff_assignments_ward"),
    )

    user_id: Mapped[UUID]
    department_id: Mapped[UUID | None]
    ward_id: Mapped[UUID | None]
