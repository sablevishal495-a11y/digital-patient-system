from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, HospitalOwned, IdMixin, TimestampMixin, hospital_fk


class Hospital(IdMixin, TimestampMixin, Base):
    __tablename__ = "hospitals"
    __table_args__ = (UniqueConstraint("code", name="uq_hospitals_code"),)

    code: Mapped[str]
    name: Mapped[str]


class Department(HospitalOwned, Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_departments_hospital_name"),
        UniqueConstraint("hospital_id", "id", name="uq_departments_hospital_id"),
    )

    hospital_id: Mapped[UUID] = mapped_column(hospital_fk("departments"))
    name: Mapped[str]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class Ward(HospitalOwned, Base):
    __tablename__ = "wards"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_wards_hospital_name"),
        UniqueConstraint("hospital_id", "id", name="uq_wards_hospital_id"),
    )

    hospital_id: Mapped[UUID] = mapped_column(hospital_fk("wards"))
    name: Mapped[str]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class Bed(HospitalOwned, Base):
    __tablename__ = "beds"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "ward_id"], ["wards.hospital_id", "wards.id"], name="fk_beds_ward"
        ),
        UniqueConstraint("hospital_id", "ward_id", "label", name="uq_beds_ward_label"),
    )

    ward_id: Mapped[UUID]
    label: Mapped[str]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
