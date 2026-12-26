"""One endpoint per role. Each returns its own shape, so a field that a role must not see is
never sent. Phase 1 returns only where the person works; later phases add the real content.
"""

from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.access import Principal, require
from app.core.db import Db
from app.core.permissions import Role
from app.modules.hospitals.models import Bed, Department, Ward
from app.modules.patients.models import Patient
from app.modules.users.models import StaffAssignment, User, UserRole

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

INDIA = ZoneInfo("Asia/Kolkata")


class WardBoyDashboard(BaseModel):
    departments: list[str]


class RecordsDashboard(BaseModel):
    departments: list[str]


class DoctorDashboard(BaseModel):
    my_departments: list[str]


class NurseWard(BaseModel):
    name: str
    beds: int


class NurseDashboard(BaseModel):
    my_wards: list[NurseWard]


class MedicalStoreDashboard(BaseModel):
    """Empty until prescriptions exist. The store must not receive anything else."""


class PatientDashboard(BaseModel):
    public_id: str
    full_name: str
    age_years: int | None
    sex: str


class RoleCount(BaseModel):
    role: Role
    people: int


class AdminDashboard(BaseModel):
    staff_by_role: list[RoleCount]
    departments: int
    wards: int
    beds: int


def _departments(db: Db, principal: Principal) -> list[str]:
    return list(
        db.scalars(
            select(Department.name)
            .where(Department.hospital_id == principal.hospital_id, Department.is_active)
            .order_by(Department.name)
        )
    )


@router.get("/ward-boy")
def ward_boy(
    principal: Annotated[Principal, require("dashboard.ward_boy")], db: Db
) -> WardBoyDashboard:
    return WardBoyDashboard(departments=_departments(db, principal))


@router.get("/records-operator")
def records_operator(
    principal: Annotated[Principal, require("dashboard.records_operator")], db: Db
) -> RecordsDashboard:
    return RecordsDashboard(departments=_departments(db, principal))


@router.get("/doctor")
def doctor(principal: Annotated[Principal, require("dashboard.doctor")], db: Db) -> DoctorDashboard:
    names = db.scalars(
        select(Department.name)
        .join(StaffAssignment, StaffAssignment.department_id == Department.id)
        .where(
            StaffAssignment.hospital_id == principal.hospital_id,
            StaffAssignment.user_id == principal.user_id,
            Department.is_active,
        )
        .order_by(Department.name)
    )
    return DoctorDashboard(my_departments=list(names))


@router.get("/nurse")
def nurse(principal: Annotated[Principal, require("dashboard.nurse")], db: Db) -> NurseDashboard:
    rows = db.execute(
        select(Ward.name, func.count(Bed.id))
        .join(StaffAssignment, StaffAssignment.ward_id == Ward.id)
        .outerjoin(Bed, (Bed.ward_id == Ward.id) & Bed.is_active)
        .where(
            StaffAssignment.hospital_id == principal.hospital_id,
            StaffAssignment.user_id == principal.user_id,
            Ward.is_active,
        )
        .group_by(Ward.id, Ward.name)
        .order_by(Ward.name)
    )
    return NurseDashboard(my_wards=[NurseWard(name=name, beds=beds) for name, beds in rows])


@router.get("/medical-store")
def medical_store(
    principal: Annotated[Principal, require("dashboard.medical_store")],
) -> MedicalStoreDashboard:
    return MedicalStoreDashboard()


@router.get("/patient")
def patient(
    principal: Annotated[Principal, require("dashboard.patient")], db: Db
) -> PatientDashboard:
    own = db.scalars(
        select(Patient).where(
            Patient.hospital_id == principal.hospital_id, Patient.id == principal.patient_id
        )
    ).one()
    return PatientDashboard(
        public_id=own.public_id,
        full_name=own.full_name,
        age_years=own.age_on(datetime.now(INDIA).date()),
        sex=own.sex,
    )


@router.get("/admin")
def admin(principal: Annotated[Principal, require("dashboard.admin")], db: Db) -> AdminDashboard:
    here = principal.hospital_id
    counts = db.execute(
        select(UserRole.role, func.count())
        .join(User, User.id == UserRole.user_id)
        .where(UserRole.hospital_id == here, User.is_active)
        .group_by(UserRole.role)
        .order_by(UserRole.role)
    )

    def total(model: type[Department] | type[Ward] | type[Bed]) -> int:
        query = select(func.count()).select_from(model)
        return db.scalar(query.where(model.hospital_id == here, model.is_active)) or 0

    return AdminDashboard(
        staff_by_role=[RoleCount(role=Role(role), people=people) for role, people in counts],
        departments=total(Department),
        wards=total(Ward),
        beds=total(Bed),
    )
