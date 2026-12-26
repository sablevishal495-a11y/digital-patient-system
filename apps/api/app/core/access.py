"""The single gate in front of every endpoint.

Each route must use exactly one of `public`, `signed_in` or `require("...")`. The app refuses to
start if a route has none, so a forgotten check cannot become an open door.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, Request
from fastapi.routing import iter_route_contexts
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.routing import BaseRoute

from app.core.config import get_settings
from app.core.db import Db, separate_transaction, set_hospital
from app.core.errors import AppError
from app.core.middleware import SAFE_METHODS
from app.core.permissions import (
    ALL_PERMISSIONS,
    PERSONAL_COMPUTER_ROLES,
    Role,
    Scope,
    scope_for,
)
from app.core.security import csrf_token_for, hospital_of_token, same, token_hash
from app.modules.audit import service as audit
from app.modules.auth.models import LoginSession, PatientAccount
from app.modules.patients.models import Patient
from app.modules.users.models import User, UserRole

SESSION_COOKIE = "__Host-dprs_session"
# Automatic refreshes send this header, so an unattended screen still locks.
BACKGROUND_HEADER = "x-background-refresh"
# Writing the activity time on every request would be wasteful.
ACTIVITY_WRITE_EVERY = timedelta(seconds=15)


@dataclass(frozen=True)
class Principal:
    """The person making the request, as proven by their session."""

    session_id: UUID
    hospital_id: UUID
    kind: Literal["staff", "patient"]
    display_name: str
    roles: tuple[Role, ...]
    active_role: Role | None
    locked: bool
    csrf_token: str
    user_id: UUID | None = None
    patient_id: UUID | None = None

    @property
    def idle_limit(self) -> timedelta:
        s = get_settings()
        if self.kind == "patient":
            return timedelta(minutes=s.patient_idle_minutes)
        if self.active_role in PERSONAL_COMPUTER_ROLES:
            return timedelta(minutes=s.lock_minutes_personal)
        return timedelta(minutes=s.lock_minutes_shared)


def may_see_patient(principal: Principal, permission: str, patient_id: UUID) -> bool:
    """The record-level check, for endpoints that open one patient."""
    match scope_for(principal.active_role, permission):
        case Scope.HOSPITAL:
            return True
        case Scope.OWN:
            return principal.patient_id == patient_id
        case _:
            return False


def _load_principal(db: Session, token: str) -> tuple[LoginSession, Principal] | None:
    hospital_id = hospital_of_token(token)
    if hospital_id is None:
        return None
    set_hospital(db, hospital_id)
    now = datetime.now(UTC)
    session = db.scalar(
        select(LoginSession).where(
            LoginSession.hospital_id == hospital_id,
            LoginSession.token_hash == token_hash(token),
            LoginSession.revoked_at.is_(None),
            LoginSession.expires_at > now,
        )
    )
    if session is None:
        return None

    csrf = csrf_token_for(token)
    if session.user_id:
        user = db.get_one(User, session.user_id)
        if not user.is_active:
            return None
        held = db.scalars(select(UserRole.role).where(UserRole.user_id == user.id))
        roles = tuple(sorted(Role(r) for r in held))
        # A role taken away by the admin stops working at once.
        active = next((r for r in roles if r == session.active_role), None)
        return session, Principal(
            session_id=session.id,
            hospital_id=hospital_id,
            kind="staff",
            display_name=user.display_name,
            roles=roles,
            active_role=active,
            locked=session.locked_at is not None,
            csrf_token=csrf,
            user_id=user.id,
        )

    account = db.get_one(PatientAccount, session.patient_account_id)
    if not account.is_active:
        return None
    patient = db.get_one(Patient, account.patient_id)
    return session, Principal(
        session_id=session.id,
        hospital_id=hospital_id,
        kind="patient",
        display_name=patient.full_name,
        roles=(Role.PATIENT,),
        active_role=Role.PATIENT,
        locked=False,
        csrf_token=csrf,
        patient_id=patient.id,
    )


def _apply_idle_limit(
    request: Request, session: LoginSession, principal: Principal
) -> Principal | None:
    """Locks a staff session, or ends a patient session, that has been idle too long."""
    now = datetime.now(UTC)
    idle = now - session.last_activity_at
    this_session = update(LoginSession).where(LoginSession.id == session.id)
    if principal.locked:
        return principal
    if idle > principal.idle_limit:
        info = audit.RequestInfo.of(request)
        ends = principal.kind == "patient"
        with separate_transaction(principal.hospital_id) as own:
            values = {"revoked_at": now, "revoked_reason": "idle"} if ends else {"locked_at": now}
            still_open = LoginSession.revoked_at.is_(None) & LoginSession.locked_at.is_(None)
            changed = own.execute(
                this_session.where(still_open).values(**values).returning(LoginSession.id)
            ).first()
            if changed:
                audit.record(
                    own,
                    info,
                    principal.hospital_id,
                    "session.expired" if ends else "session.locked",
                    user_id=principal.user_id,
                    actor_patient_id=principal.patient_id,
                    role=principal.active_role,
                    reason="idle",
                )
        return None if ends else replace(principal, locked=True)
    if BACKGROUND_HEADER not in request.headers and idle > ACTIVITY_WRITE_EVERY:
        with separate_transaction(principal.hospital_id) as own:
            own.execute(this_session.values(last_activity_at=now))
    return principal


class AccessRule:
    """Dependency that returns the principal, or stops the request."""

    def __init__(
        self,
        kind: Literal["public", "signed_in", "permission"],
        permission: str | None = None,
        *,
        allow_locked: bool = False,
    ) -> None:
        if permission is not None and permission not in ALL_PERMISSIONS:
            raise ValueError(f"Unknown permission: {permission}")
        self.kind = kind
        self.permission = permission
        self.allow_locked = allow_locked

    def __call__(self, request: Request, db: Db) -> Principal | None:
        if self.kind == "public":
            return None

        token = request.cookies.get(SESSION_COOKIE)
        loaded = _load_principal(db, token) if token else None
        principal = _apply_idle_limit(request, *loaded) if loaded else None
        if principal is None:
            raise AppError("not_signed_in")
        if request.method not in SAFE_METHODS and not same(
            request.headers.get("x-csrf-token", ""), principal.csrf_token
        ):
            raise AppError("csrf_failed")
        if principal.locked and not self.allow_locked:
            raise AppError("session_locked")
        if self.permission is not None:
            if principal.active_role is None:
                raise AppError("role_not_chosen")
            if scope_for(principal.active_role, self.permission) is None:
                self._record_denied(request, principal)
                raise AppError("not_allowed")
        return principal

    def _record_denied(self, request: Request, principal: Principal) -> None:
        with separate_transaction(principal.hospital_id) as own:
            audit.record(
                own,
                audit.RequestInfo.of(request),
                principal.hospital_id,
                "access.denied",
                outcome="denied",
                user_id=principal.user_id,
                actor_patient_id=principal.patient_id,
                role=principal.active_role,
                resource_type="permission",
                resource_id=self.permission,
            )


public = Depends(AccessRule("public"))
SignedIn = Annotated[Principal, Depends(AccessRule("signed_in"))]
SignedInOrLocked = Annotated[Principal, Depends(AccessRule("signed_in", allow_locked=True))]


def require(permission: str) -> Principal:
    """Use as `Annotated[Principal, require("dashboard.doctor")]`."""
    rule: Principal = Depends(AccessRule("permission", permission))
    return rule


def access_rules(routes: Sequence[BaseRoute]) -> dict[tuple[str, str], AccessRule]:
    """Every API endpoint with its rule. Raises if one has no rule or more than one."""
    found: dict[tuple[str, str], AccessRule] = {}
    for route in iter_route_contexts(routes):
        dependant = getattr(route, "dependant", None)
        if dependant is None:
            continue  # the documentation pages, which exist only in development
        rules = [d.call for d in dependant.dependencies if isinstance(d.call, AccessRule)]
        name = f"{sorted(route.methods or [])} {route.path}"
        if len(rules) != 1:
            raise RuntimeError(f"{name} must declare exactly one access rule, found {len(rules)}")
        for method in route.methods or []:
            found[(method, str(route.path))] = rules[0]
    return found
