"""Made-up sample data. Every name is marked SAMPLE and no phone number can be real.

Passwords, PINs and two-step secrets are random. They are written to .local/, which is never
committed. Phase 2 adds the full set of 30 sample patients.
"""

import json
import secrets
import string
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pyotp
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import TWO_STEP_ROLES, Role
from app.core.security import encrypt, hash_secret
from app.modules.models import (
    Bed,
    Department,
    Hospital,
    Patient,
    PatientAccount,
    StaffAssignment,
    User,
    UserRole,
    Ward,
)

DEPARTMENTS = ["General Medicine", "Orthopaedics", "Paediatrics"]
WARDS = {"Ward A (Women)": 6, "Ward B (Men)": 6}

# Not a valid hash, so nobody can log in before a real password is set.
NO_LOGIN = "!"

# username, display name, roles, department, ward
STAFF: list[tuple[str, str, list[Role], str | None, str | None]] = [
    ("ward.sample", "SAMPLE Ganesh Jadhav", [Role.WARD_BOY], None, None),
    ("records.sample", "SAMPLE Kavita More", [Role.RECORDS_OPERATOR], None, None),
    ("doctor.sample", "SAMPLE Dr Meera Kulkarni", [Role.DOCTOR], "General Medicine", None),
    ("doctor2.sample", "SAMPLE Dr Arjun Nair", [Role.DOCTOR], "Orthopaedics", None),
    ("nurse.sample", "SAMPLE Sunita Pawar", [Role.NURSE], None, "Ward A (Women)"),
    ("store.sample", "SAMPLE Imtiaz Khan", [Role.MEDICAL_STORE], None, None),
    ("admin.sample", "SAMPLE Rohan Deshmukh", [Role.ADMIN], None, None),
    (
        "tworoles.sample",
        "SAMPLE Pooja Shinde",
        [Role.WARD_BOY, Role.RECORDS_OPERATOR],
        None,
        None,
    ),
]

# public ID, name, date of birth, sex, phone, language. The first two share one phone.
PATIENTS = [
    ("P-000001", "SAMPLE Asha Patil", date(1958, 3, 12), "female", "+910000000001", "mr"),
    ("P-000002", "SAMPLE Ramesh Patil", date(1954, 11, 2), "male", "+910000000001", "mr"),
    ("P-000003", "SAMPLE Imran Shaikh", date(1990, 6, 25), "male", "+910000000002", "hi"),
]


def _password() -> str:
    # No letters or digits that look alike, because people will copy these by hand.
    alphabet = "".join(set(string.ascii_letters + string.digits) - set("0O1lIo"))
    return "-".join("".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(3))


def _unique_pins(count: int) -> list[str]:
    pins: set[str] = set()
    while len(pins) < count:
        pins.add(f"{secrets.randbelow(1_000_000):06d}")
    return list(pins)


def _add_everything(db: Session, code: str) -> Hospital:
    hospital = Hospital(code=code, name="SAMPLE City Hospital")
    db.add(hospital)
    db.flush()
    here = hospital.id

    departments = {n: Department(hospital_id=here, name=n) for n in DEPARTMENTS}
    wards = {n: Ward(hospital_id=here, name=n) for n in WARDS}
    db.add_all([*departments.values(), *wards.values()])
    db.flush()
    for name, count in WARDS.items():
        db.add_all(
            Bed(hospital_id=here, ward_id=wards[name].id, label=f"{n:02d}")
            for n in range(1, count + 1)
        )

    for username, display_name, roles, department, ward in STAFF:
        user = User(
            hospital_id=here, username=username, display_name=display_name, password_hash=NO_LOGIN
        )
        db.add(user)
        db.flush()
        db.add_all(UserRole(hospital_id=here, user_id=user.id, role=r) for r in roles)
        if department or ward:
            db.add(
                StaffAssignment(
                    hospital_id=here,
                    user_id=user.id,
                    department_id=departments[department].id if department else None,
                    ward_id=wards[ward].id if ward else None,
                )
            )

    for public_id, name, born, sex, phone, language in PATIENTS:
        patient = Patient(
            hospital_id=here,
            public_id=public_id,
            full_name=name,
            date_of_birth=born,
            sex=sex,
            phone=phone,
            preferred_language=language,
        )
        db.add(patient)
        db.flush()
        db.add(PatientAccount(hospital_id=here, patient_id=patient.id, pin_hash=NO_LOGIN))
    db.flush()
    return hospital


def _set_new_credentials(db: Session, hospital: Hospital) -> dict[str, Any]:
    staff = []
    for username, display_name, roles, _, _ in STAFF:
        user = db.scalars(
            select(User).where(User.hospital_id == hospital.id, User.username == username)
        ).one()
        password = _password()
        user.password_hash = hash_secret(password)
        user.failed_login_count = 0
        user.locked_until = None
        secret = None
        if TWO_STEP_ROLES.intersection(roles):
            secret = pyotp.random_base32()
            user.totp_secret_encrypted = encrypt(secret, user.id)
            user.totp_confirmed_at = datetime.now(UTC)
            user.totp_last_step = None
        staff.append(
            {
                "username": username,
                "password": password,
                "name": display_name,
                "roles": [str(r) for r in roles],
                "two_step_secret": secret,
            }
        )

    patients = []
    for (public_id, name, _, _, phone, _), pin in zip(
        PATIENTS, _unique_pins(len(PATIENTS)), strict=True
    ):
        account = db.scalars(
            select(PatientAccount)
            .join(Patient, Patient.id == PatientAccount.patient_id)
            .where(Patient.hospital_id == hospital.id, Patient.public_id == public_id)
        ).one()
        account.pin_hash = hash_secret(pin)
        account.failed_pin_count = 0
        account.locked_until = None
        patients.append(
            {"id": public_id, "name": name, "phone": phone.removeprefix("+91"), "pin": pin}
        )
    return {"staff": staff, "patients": patients}


def _as_text(data: dict[str, Any]) -> str:
    lines = [
        "DEMO LOGINS - made-up people only. Do not share or commit this file.",
        "",
        "STAFF",
        f"{'Username':<18}{'Password':<20}{'Roles':<30}Two-step login",
    ]
    for s in data["staff"]:
        two_step = "needed" if s["two_step_secret"] else "-"
        lines.append(f"{s['username']:<18}{s['password']:<20}{', '.join(s['roles']):<30}{two_step}")
    lines += [
        "",
        "To get the current 6-digit code for a doctor or admin:",
        "  docker compose exec api python -m app.cli code doctor.sample",
        "",
        "PATIENTS",
        f"{'Phone':<14}{'PIN':<9}{'ID':<11}Name",
    ]
    lines += [f"{p['phone']:<14}{p['pin']:<9}{p['id']:<11}{p['name']}" for p in data["patients"]]
    lines += ["", "The patient's one-time code is written to .local/otp-outbox.txt", ""]
    return "\n".join(lines)


def seed(db: Session, code: str, folder: Path) -> str:
    """Safe to run at every start: it adds only what is missing."""
    hospital = db.scalar(select(Hospital).where(Hospital.code == code))
    credentials = folder / "demo-credentials.json"
    if hospital and credentials.exists():
        return "Sample data is already there. Nothing changed."
    if hospital is None:
        hospital = _add_everything(db, code)
    data = _set_new_credentials(db, hospital)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "demo-credentials.txt").write_text(_as_text(data), encoding="utf-8")
    credentials.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return "Sample data is ready. Logins are in .local/demo-credentials.txt"
