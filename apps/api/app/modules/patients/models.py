from datetime import date
from uuid import UUID

from sqlalchemy import ForeignKeyConstraint, Index, SmallInteger, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, HospitalOwned, hospital_fk


class Patient(HospitalOwned, Base):
    __tablename__ = "patients"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "merged_into_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_patients_merged_into",
        ),
        UniqueConstraint("hospital_id", "public_id", name="uq_patients_hospital_public_id"),
        UniqueConstraint("hospital_id", "id", name="uq_patients_hospital_id"),
        Index("ix_patients_hospital_phone", "hospital_id", "phone"),
    )

    hospital_id: Mapped[UUID] = mapped_column(hospital_fk("patients"))
    public_id: Mapped[str]
    full_name: Mapped[str]
    date_of_birth: Mapped[date | None]
    estimated_age_years: Mapped[int | None] = mapped_column(SmallInteger)
    estimated_age_recorded_on: Mapped[date | None]
    sex: Mapped[str]
    phone: Mapped[str | None]
    address: Mapped[str | None]
    guardian_name: Mapped[str | None]
    preferred_language: Mapped[str] = mapped_column(server_default=text("'en'"))
    abha_number: Mapped[str | None]
    abha_address: Mapped[str | None]
    merged_into_id: Mapped[UUID | None]

    def age_on(self, day: date) -> int | None:
        """Age in whole years. An estimated age grows from the day it was written down."""
        if self.date_of_birth:
            born = self.date_of_birth
            return day.year - born.year - ((day.month, day.day) < (born.month, born.day))
        if self.estimated_age_years is not None and self.estimated_age_recorded_on:
            return self.estimated_age_years + (day - self.estimated_age_recorded_on).days // 365
        return None
