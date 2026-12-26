"""Login for staff (password, then a code for doctors and admins) and patients (OTP and PIN).

Failures are saved with an explicit commit before the error is raised. Otherwise the error would
undo the failure count, and the lockout would never happen.
"""

import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, NoReturn
from uuid import UUID

import pyotp
import segno
from sqlalchemy import case, func, select, text, update
from sqlalchemy.orm import Session

from app.core.access import Principal
from app.core.config import get_settings
from app.core.db import separate_transaction, set_hospital
from app.core.errors import AppError
from app.core.permissions import TWO_STEP_ROLES, Role
from app.core.ratelimit import get_temporary, limit, put_temporary, take_temporary
from app.core.security import (
    decrypt,
    encrypt,
    hash_secret,
    hospital_of_token,
    keyed_hash,
    needs_rehash,
    new_token,
    same,
    token_hash,
    verify_secret,
)
from app.modules.audit import service as audit
from app.modules.audit.service import RequestInfo
from app.modules.auth.models import LoginSession, PatientAccount
from app.modules.auth.otp_sender import OtpSender
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import Patient
from app.modules.users.models import User, UserRole

Step = Literal["code", "set_up_code", "otp_and_pin"]
CODE_TRIES_PER_STEP = 5
TOTP_SECONDS = 30


# --- Shared helpers -------------------------------------------------------------------------


def _use_login_hospital(db: Session) -> Hospital:
    """The hospital this installation's login page belongs to."""
    code = get_settings().hospital_code
    db.execute(text("SELECT set_config('app.hospital_code', :c, true)"), {"c": code})
    hospital = db.scalar(select(Hospital).where(Hospital.code == code))
    if hospital is None:
        raise AppError("service_unavailable")
    set_hospital(db, hospital.id)
    return hospital


def _step_key(token: str) -> str:
    return f"step:{token_hash(token).hex()}"


def _start_step(hospital_id: UUID, step: Step, **values: Any) -> str:
    token = new_token(hospital_id)
    put_temporary(
        _step_key(token),
        {"step": step, "hospital_id": str(hospital_id), **values},
        get_settings().login_step_minutes * 60,
    )
    return token


def _load_step(
    db: Session, token: str | None, step: Step, *, is_guess: bool = True
) -> tuple[str, dict[str, Any], UUID]:
    data = get_temporary(_step_key(token)) if token else None
    if token is None or data is None or data["step"] != step:
        raise AppError("login_step_expired")
    # A separate counter, so that several guesses sent at the same moment are all counted.
    if is_guess:
        limit("step-tries", token_hash(token).hex(), CODE_TRIES_PER_STEP, 600)
    hospital_id = hospital_of_token(token)
    if hospital_id is None or str(hospital_id) != data["hospital_id"]:
        raise AppError("login_step_expired")
    set_hospital(db, hospital_id)
    return token, data, hospital_id


def _finish_step(token: str) -> None:
    if not take_temporary(_step_key(token)):
        raise AppError("login_step_expired")


def _create_session(
    db: Session,
    info: RequestInfo,
    hospital_id: UUID,
    *,
    user_id: UUID | None = None,
    account_id: UUID | None = None,
    active_role: Role | None,
) -> str:
    token = new_token(hospital_id)
    now = datetime.now(UTC)
    db.add(
        LoginSession(
            hospital_id=hospital_id,
            user_id=user_id,
            patient_account_id=account_id,
            token_hash=token_hash(token),
            active_role=active_role,
            last_activity_at=now,
            expires_at=now + timedelta(hours=get_settings().session_hours),
            ip=info.ip,
            device=info.device,
        )
    )
    db.flush()
    return token


# --- Staff ----------------------------------------------------------------------------------


def _fail_staff(
    db: Session, info: RequestInfo, hospital_id: UUID, user: User | None, action: str, code: str
) -> NoReturn:
    """Counts the failure, locks the account after too many, saves that, then refuses."""
    s = get_settings()
    now = datetime.now(UTC)
    # While an account is locked, more failures do not add up or extend the lock.
    if user is not None and not _is_locked(user.locked_until):
        reached = User.failed_login_count + 1 >= s.login_max_failures
        until = now + timedelta(minutes=s.login_lock_minutes)
        db.execute(
            update(User)
            .where(User.id == user.id)
            .values(
                failed_login_count=case((reached, 0), else_=User.failed_login_count + 1),
                locked_until=case((reached, until), else_=User.locked_until),
            )
        )
        locked = db.scalar(select(User.locked_until == until).where(User.id == user.id))
        if locked:
            audit.record(db, info, hospital_id, "account.locked", outcome="denied", user_id=user.id)
    # The typed username is not stored: people sometimes type their password there.
    audit.record(
        db, info, hospital_id, action, outcome="failure", user_id=user.id if user else None
    )
    db.commit()
    raise AppError(code)


def _roles_of(db: Session, user: User) -> list[Role]:
    return sorted(
        Role(r) for r in db.scalars(select(UserRole.role).where(UserRole.user_id == user.id))
    )


def _is_locked(until: datetime | None) -> bool:
    return until is not None and until > datetime.now(UTC)


def _complete_staff_login(db: Session, info: RequestInfo, user: User, roles: list[Role]) -> str:
    user.failed_login_count = 0
    user.locked_until = None
    active = roles[0] if len(roles) == 1 else None
    token = _create_session(db, info, user.hospital_id, user_id=user.id, active_role=active)
    audit.record(db, info, user.hospital_id, "login", user_id=user.id, role=active)
    return token


def staff_login(
    db: Session, info: RequestInfo, username: str, password: str
) -> tuple[Literal["code", "set_up_code", "done"], str]:
    """Returns the next step with either a login-step token or a session token."""
    s = get_settings()
    username = username.lower()
    limit("login-ip", str(info.ip), s.login_per_ip_per_minute, 60)
    limit("login-user", keyed_hash("user", username), s.login_per_user_per_5_minutes, 300)

    hospital = _use_login_hospital(db)
    user = db.scalar(select(User).where(User.hospital_id == hospital.id, User.username == username))
    correct = verify_secret(user.password_hash if user else None, password)
    if user is None or not correct or not user.is_active or _is_locked(user.locked_until):
        # The same answer in every case, so nobody can find out which usernames exist.
        _fail_staff(db, info, hospital.id, user, "login.password", "invalid_credentials")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_secret(password)
    roles = _roles_of(db, user)
    if TWO_STEP_ROLES.intersection(roles):
        if user.totp_confirmed_at:
            return "code", _start_step(hospital.id, "code", user_id=str(user.id))
        secret = encrypt(pyotp.random_base32(), user.id).hex()
        step = _start_step(hospital.id, "set_up_code", user_id=str(user.id), secret=secret)
        return "set_up_code", step
    return "done", _complete_staff_login(db, info, user, roles)


def _matching_step(secret: str, code: str, last_step: int | None) -> int | None:
    """The time step this code belongs to, or None. A step that was used before is refused."""
    totp = pyotp.TOTP(secret, interval=TOTP_SECONDS)
    current = int(datetime.now(UTC).timestamp()) // TOTP_SECONDS
    for step in (current, current - 1, current + 1):
        if same(totp.at(step * TOTP_SECONDS), code) and (last_step is None or step > last_step):
            return step
    return None


def _user_for_step(db: Session, data: dict[str, Any]) -> User:
    # Locked for update: the same code sent twice at once must work only once.
    user = db.scalar(select(User).where(User.id == UUID(data["user_id"])).with_for_update())
    if user is None or not user.is_active or _is_locked(user.locked_until):
        raise AppError("invalid_code")
    return user


def staff_code(db: Session, info: RequestInfo, step_token: str | None, code: str) -> str:
    token, data, hospital_id = _load_step(db, step_token, "code")
    user = _user_for_step(db, data)
    if user.totp_secret_encrypted is None:
        raise AppError("login_step_expired")
    used = _matching_step(decrypt(user.totp_secret_encrypted, user.id), code, user.totp_last_step)
    if used is None:
        _fail_staff(db, info, hospital_id, user, "login.code", "invalid_code")
    _finish_step(token)
    user.totp_last_step = used
    return _complete_staff_login(db, info, user, _roles_of(db, user))


def two_step_setup(db: Session, step_token: str | None) -> tuple[str, str]:
    """The secret and its QR picture, for an authenticator app on the user's phone."""
    _, data, _ = _load_step(db, step_token, "set_up_code", is_guess=False)
    user = _user_for_step(db, data)
    secret = decrypt(bytes.fromhex(data["secret"]), user.id)
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name="Patient Records")
    image = segno.make(uri, error="m").svg_data_uri(scale=5, dark="#1C2440", light="#FFFFFF")
    return secret, image


def confirm_two_step_setup(
    db: Session, info: RequestInfo, step_token: str | None, code: str
) -> str:
    token, data, hospital_id = _load_step(db, step_token, "set_up_code")
    user = _user_for_step(db, data)
    if user.totp_confirmed_at is not None:
        raise AppError("login_step_expired")
    secret = decrypt(bytes.fromhex(data["secret"]), user.id)
    used = _matching_step(secret, code, None)
    if used is None:
        _fail_staff(db, info, hospital_id, user, "two_step.set_up", "invalid_code")
    _finish_step(token)
    user.totp_secret_encrypted = encrypt(secret, user.id)
    user.totp_confirmed_at = datetime.now(UTC)
    user.totp_last_step = used
    audit.record(db, info, hospital_id, "two_step.set_up", user_id=user.id)
    return _complete_staff_login(db, info, user, _roles_of(db, user))


# --- An open session ------------------------------------------------------------------------


def unlock(db: Session, info: RequestInfo, principal: Principal, password: str) -> None:
    if principal.user_id is None:
        raise AppError("not_allowed")
    limit("unlock", str(principal.session_id), get_settings().login_per_user_per_5_minutes, 300)
    user = db.get_one(User, principal.user_id)
    correct = verify_secret(user.password_hash, password)
    if _is_locked(user.locked_until):
        end_session(db, info, principal, "locked_out")
        db.commit()
        raise AppError("not_signed_in")
    if not correct:
        _fail_staff(db, info, principal.hospital_id, user, "session.unlock", "invalid_credentials")
    user.failed_login_count = 0
    db.execute(
        update(LoginSession)
        .where(LoginSession.id == principal.session_id)
        .values(locked_at=None, last_activity_at=datetime.now(UTC))
    )
    audit.record(
        db,
        info,
        principal.hospital_id,
        "session.unlock",
        user_id=user.id,
        role=principal.active_role,
    )


def end_session(db: Session, info: RequestInfo, principal: Principal, reason: str) -> None:
    db.execute(
        update(LoginSession)
        .where(LoginSession.id == principal.session_id)
        .values(revoked_at=datetime.now(UTC), revoked_reason=reason)
    )
    audit.record(
        db,
        info,
        principal.hospital_id,
        "logout",
        user_id=principal.user_id,
        actor_patient_id=principal.patient_id,
        role=principal.active_role,
        reason=reason,
    )


def choose_role(db: Session, info: RequestInfo, principal: Principal, role: Role) -> str:
    """Switches the active role. The session gets a new token whenever its power changes."""
    if principal.kind != "staff" or role not in principal.roles:
        audit.record(
            db,
            info,
            principal.hospital_id,
            "role.chosen",
            outcome="denied",
            user_id=principal.user_id,
            actor_patient_id=principal.patient_id,
            role=principal.active_role,
            resource_type="role",
            resource_id=role,
        )
        db.commit()
        raise AppError("not_allowed")
    token = new_token(principal.hospital_id)
    db.execute(
        update(LoginSession)
        .where(LoginSession.id == principal.session_id)
        .values(token_hash=token_hash(token), active_role=role, last_activity_at=datetime.now(UTC))
    )
    audit.record(
        db, info, principal.hospital_id, "role.chosen", user_id=principal.user_id, role=role
    )
    return token


# --- Patients -------------------------------------------------------------------------------


def normalise_phone(raw: str) -> str:
    """Indian numbers as +91 and ten digits.

    Real mobile numbers start with 6 to 9. Numbers starting with 00000 can never be real, so
    they are accepted for sample patients while PILOT_MODE is off.
    """
    digits = re.sub(r"[\s()-]", "", raw)
    match = re.fullmatch(r"(?:\+?91|0)?([0-9]{10})", digits)
    if match:
        number = match.group(1)
        is_sample = number.startswith("00000") and not get_settings().pilot_mode
        if number[0] in "6789" or is_sample:
            return f"+91{number}"
    raise AppError("invalid_request")


def _accounts_on_phone(db: Session, hospital_id: UUID, phone: str) -> list[PatientAccount]:
    return list(
        db.scalars(
            select(PatientAccount)
            .join(Patient, Patient.id == PatientAccount.patient_id)
            .where(
                PatientAccount.hospital_id == hospital_id,
                PatientAccount.is_active,
                Patient.phone == phone,
                Patient.merged_into_id.is_(None),
            )
            .order_by(PatientAccount.id)
        )
    )


def start_patient_login(
    db: Session, info: RequestInfo, raw_phone: str
) -> tuple[str, UUID, str, str]:
    """Prepares the step. The answer never says whether the phone number is registered."""
    s = get_settings()
    phone = normalise_phone(raw_phone)
    limit("otp-ip", str(info.ip), s.otp_per_ip_per_10_minutes, 600)
    limit("otp-phone", keyed_hash("phone", phone), s.otp_per_phone_per_10_minutes, 600)
    hospital = _use_login_hospital(db)
    code = f"{secrets.randbelow(1_000_000):06d}"
    token = _start_step(
        hospital.id,
        "otp_and_pin",
        # Encrypted, so that a copy of Redis does not give away phone numbers.
        phone=encrypt(phone, hospital.id).hex(),
        otp=keyed_hash("otp", code),
    )
    return token, hospital.id, phone, code


def send_otp_if_registered(sender: OtpSender, hospital_id: UUID, phone: str, code: str) -> None:
    """Runs after the answer is sent, so its timing reveals nothing either."""
    with separate_transaction(hospital_id) as db:
        registered = bool(_accounts_on_phone(db, hospital_id, phone))
    if registered:
        sender.send(phone, code)


def finish_patient_login(
    db: Session, info: RequestInfo, step_token: str | None, otp: str, pin: str
) -> str:
    """The OTP proves the phone. The PIN picks the person among family members who share it."""
    s = get_settings()
    now = datetime.now(UTC)
    token, data, hospital_id = _load_step(db, step_token, "otp_and_pin")
    phone = decrypt(bytes.fromhex(data["phone"]), hospital_id)
    accounts = _accounts_on_phone(db, hospital_id, phone)

    otp_ok = same(data["otp"], keyed_hash("otp", otp))
    # Every PIN is checked even when the OTP is wrong, so timing gives no hint.
    matches = [a for a in accounts if verify_secret(a.pin_hash, pin)]
    if not accounts:
        verify_secret(None, pin)
    usable = [a for a in matches if not _is_locked(a.locked_until)]

    if not otp_ok or len(usable) != 1:
        if otp_ok:
            # Someone holding the phone is guessing. Any profile on it could be the target.
            window = now - timedelta(hours=s.pin_lock_hours)
            recent = func.coalesce(PatientAccount.last_failed_at > window, False)
            count = case((recent, PatientAccount.failed_pin_count + 1), else_=1)
            until = now + timedelta(hours=s.pin_lock_hours)
            db.execute(
                update(PatientAccount)
                .where(PatientAccount.id.in_([a.id for a in accounts]))
                .values(
                    failed_pin_count=count,
                    last_failed_at=now,
                    locked_until=case(
                        (count >= s.pin_max_failures, until), else_=PatientAccount.locked_until
                    ),
                )
            )
        audit.record(db, info, hospital_id, "login.patient", outcome="failure")
        db.commit()
        raise AppError("invalid_otp_or_pin")

    _finish_step(token)
    account = usable[0]
    account.failed_pin_count = 0
    account.locked_until = None
    session = _create_session(
        db, info, hospital_id, account_id=account.id, active_role=Role.PATIENT
    )
    audit.record(
        db,
        info,
        hospital_id,
        "login",
        actor_patient_id=account.patient_id,
        role=Role.PATIENT,
        patient_id=account.patient_id,
    )
    return session
