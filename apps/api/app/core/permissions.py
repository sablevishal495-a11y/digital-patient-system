"""Who may do what: section 3 of the specification written as data.

Everything is denied unless it is listed here. A listed permission still has a scope, which
limits *which* records the role may touch.
"""

from enum import StrEnum


class Role(StrEnum):
    WARD_BOY = "ward_boy"
    RECORDS_OPERATOR = "records_operator"
    DOCTOR = "doctor"
    NURSE = "nurse"
    MEDICAL_STORE = "medical_store"
    ADMIN = "admin"
    PATIENT = "patient"


STAFF_ROLES = frozenset(Role) - {Role.PATIENT}
TWO_STEP_ROLES = frozenset({Role.DOCTOR, Role.ADMIN})
PERSONAL_COMPUTER_ROLES = frozenset({Role.DOCTOR, Role.ADMIN})


class Scope(StrEnum):
    HOSPITAL = "hospital"  # any record in the user's own hospital
    OWN = "own"  # a patient's own record
    OWN_RELEASED = "own_released"  # own record, after a doctor has released it
    CARE = "care"  # the doctor's queue, a scan during an active visit, or emergency access
    ASSIGNED_WARD = "assigned_ward"  # patients admitted to the nurse's ward
    ACTIVE_PRESCRIPTION = "active_prescription"  # a signed prescription being dispensed


# Scopes whose rule needs tables that do not exist yet. They always answer "no" until the phase
# that builds visits, wards and prescriptions also builds the rule.
NOT_BUILT_YET = frozenset(
    {Scope.OWN_RELEASED, Scope.CARE, Scope.ASSIGNED_WARD, Scope.ACTIVE_PRESCRIPTION}
)

GRANTS: dict[Role, dict[str, Scope]] = {
    Role.WARD_BOY: {
        "dashboard.ward_boy": Scope.HOSPITAL,
        "identity.view": Scope.HOSPITAL,
        "identity.create": Scope.HOSPITAL,
        "identity.edit": Scope.HOSPITAL,
        "visit.view": Scope.HOSPITAL,
        "visit.create": Scope.HOSPITAL,
        "visit.edit": Scope.HOSPITAL,
        "consent.record": Scope.HOSPITAL,
    },
    Role.RECORDS_OPERATOR: {
        "dashboard.records_operator": Scope.HOSPITAL,
        "identity.view": Scope.HOSPITAL,
        "visit.view": Scope.HOSPITAL,
        "consent.view_status": Scope.HOSPITAL,
        "document.view": Scope.HOSPITAL,
        "document.upload": Scope.HOSPITAL,
        "document.check": Scope.HOSPITAL,
        "allergy.check_from_paper": Scope.HOSPITAL,
        "clinical.check_from_paper": Scope.HOSPITAL,
        "prescription.check_from_paper": Scope.HOSPITAL,
    },
    Role.DOCTOR: {
        "dashboard.doctor": Scope.HOSPITAL,
        "identity.view": Scope.HOSPITAL,
        "visit.view": Scope.HOSPITAL,
        "visit.update_own": Scope.CARE,
        "consent.view_status": Scope.HOSPITAL,
        "document.view": Scope.CARE,
        "document.upload": Scope.CARE,
        "allergy.view": Scope.CARE,
        "allergy.add": Scope.CARE,
        "allergy.edit": Scope.CARE,
        "clinical.view": Scope.CARE,
        "clinical.add": Scope.CARE,
        "clinical.edit": Scope.CARE,
        "prescription.view": Scope.CARE,
        "prescription.create": Scope.CARE,
        "prescription.sign": Scope.CARE,
        "prescription.cancel": Scope.CARE,
        "dispensing.view": Scope.CARE,
        "vitals.view": Scope.CARE,
        "emergency_access.start": Scope.HOSPITAL,
    },
    Role.NURSE: {
        "dashboard.nurse": Scope.HOSPITAL,
        "identity.view": Scope.HOSPITAL,
        "visit.view": Scope.ASSIGNED_WARD,
        "consent.view_status": Scope.HOSPITAL,
        "document.view": Scope.ASSIGNED_WARD,
        "allergy.view": Scope.ASSIGNED_WARD,
        "allergy.add": Scope.ASSIGNED_WARD,
        "clinical.view": Scope.ASSIGNED_WARD,
        "prescription.view": Scope.ASSIGNED_WARD,
        "dispensing.view": Scope.ASSIGNED_WARD,
        "vitals.view": Scope.ASSIGNED_WARD,
        "vitals.create": Scope.ASSIGNED_WARD,
    },
    Role.MEDICAL_STORE: {
        "dashboard.medical_store": Scope.HOSPITAL,
        "identity.view_basic": Scope.ACTIVE_PRESCRIPTION,
        "allergy.view": Scope.ACTIVE_PRESCRIPTION,
        "prescription.view_signed": Scope.ACTIVE_PRESCRIPTION,
        "dispensing.view": Scope.ACTIVE_PRESCRIPTION,
        "dispensing.create": Scope.ACTIVE_PRESCRIPTION,
    },
    Role.PATIENT: {
        "dashboard.patient": Scope.OWN,
        "identity.view": Scope.OWN,
        "visit.view": Scope.OWN,
        "consent.view_status": Scope.OWN,
        "consent.withdraw": Scope.OWN,
        "document.view": Scope.OWN_RELEASED,
        "allergy.view": Scope.OWN,
        "clinical.view": Scope.OWN_RELEASED,
        "prescription.view": Scope.OWN,
        "dispensing.view": Scope.OWN,
        "vitals.view": Scope.OWN,
        "access_history.view": Scope.OWN,
    },
    Role.ADMIN: {
        "dashboard.admin": Scope.HOSPITAL,
        "identity.view": Scope.HOSPITAL,
        "visit.view": Scope.HOSPITAL,
        "consent.view_status": Scope.HOSPITAL,
        "users.manage": Scope.HOSPITAL,
        "settings.manage": Scope.HOSPITAL,
        "audit.view": Scope.HOSPITAL,
    },
}

ALL_PERMISSIONS = frozenset(name for grants in GRANTS.values() for name in grants)


def scope_for(role: Role | None, permission: str) -> Scope | None:
    if permission not in ALL_PERMISSIONS:
        raise ValueError(f"Unknown permission: {permission}")
    if role is None:
        return None
    scope = GRANTS[role].get(permission)
    return None if scope in NOT_BUILT_YET else scope
