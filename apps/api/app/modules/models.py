"""Imports every model, so that migrations and relationships see all tables."""

from app.modules.audit.models import AuditLog
from app.modules.auth.models import LoginSession, PatientAccount
from app.modules.hospitals.models import Bed, Department, Hospital, Ward
from app.modules.patients.models import Patient
from app.modules.users.models import StaffAssignment, User, UserRole

__all__ = [
    "AuditLog",
    "Bed",
    "Department",
    "Hospital",
    "LoginSession",
    "Patient",
    "PatientAccount",
    "StaffAssignment",
    "User",
    "UserRole",
    "Ward",
]
