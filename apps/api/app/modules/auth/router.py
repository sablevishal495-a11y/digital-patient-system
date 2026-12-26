from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response, status

from app.core.access import SESSION_COOKIE, Principal, SignedIn, SignedInOrLocked, public
from app.core.config import get_settings
from app.core.db import Db
from app.modules.audit.service import RequestInfo
from app.modules.auth import service
from app.modules.auth.otp_sender import OtpSender, get_otp_sender
from app.modules.auth.schemas import (
    CodeIn,
    LoginIn,
    Me,
    NextStep,
    PatientLoginIn,
    PatientOtpIn,
    RoleIn,
    TwoStepSetup,
    UnlockIn,
)
from app.modules.hospitals.models import Hospital

router = APIRouter(prefix="/auth", tags=["auth"])

STEP_COOKIE = "__Host-dprs_step"
StepToken = Annotated[str | None, Cookie(alias=STEP_COOKIE)]


def _set_cookie(response: Response, name: str, token: str, max_age: int) -> None:
    # "lax" and not "strict", so that opening a patient's QR link keeps the user logged in.
    # Changes are protected by the CSRF token and the origin check.
    response.set_cookie(
        name, token, max_age=max_age, path="/", secure=True, httponly=True, samesite="lax"
    )


def _clear_cookie(response: Response, name: str) -> None:
    response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="lax")


def _set_step(response: Response, token: str) -> None:
    _set_cookie(response, STEP_COOKIE, token, get_settings().login_step_minutes * 60)


def _set_session(response: Response, token: str) -> NextStep:
    _clear_cookie(response, STEP_COOKIE)
    _set_cookie(response, SESSION_COOKIE, token, get_settings().session_hours * 3600)
    return NextStep(next="done")


@router.post("/login", dependencies=[public])
def login(body: LoginIn, request: Request, response: Response, db: Db) -> NextStep:
    step, token = service.staff_login(
        db, RequestInfo.of(request), body.username, body.password.get_secret_value()
    )
    if step == "done":
        return _set_session(response, token)
    _set_step(response, token)
    return NextStep(next=step)


@router.post("/login/code", dependencies=[public])
def login_code(
    body: CodeIn, request: Request, response: Response, db: Db, step: StepToken = None
) -> NextStep:
    token = service.staff_code(db, RequestInfo.of(request), step, body.code)
    return _set_session(response, token)


@router.post("/login/two-step-setup", dependencies=[public])
def two_step_setup(db: Db, step: StepToken = None) -> TwoStepSetup:
    secret, qr_image = service.two_step_setup(db, step)
    return TwoStepSetup(secret=secret, qr_image=qr_image)


@router.post("/login/two-step-setup/confirm", dependencies=[public])
def confirm_two_step_setup(
    body: CodeIn, request: Request, response: Response, db: Db, step: StepToken = None
) -> NextStep:
    token = service.confirm_two_step_setup(db, RequestInfo.of(request), step, body.code)
    return _set_session(response, token)


@router.post("/patient/otp", dependencies=[public], status_code=status.HTTP_202_ACCEPTED)
def patient_otp(
    body: PatientOtpIn,
    request: Request,
    response: Response,
    db: Db,
    background: BackgroundTasks,
    sender: Annotated[OtpSender, Depends(get_otp_sender)],
) -> NextStep:
    token, hospital_id, phone, code = service.start_patient_login(
        db, RequestInfo.of(request), body.phone
    )
    background.add_task(service.send_otp_if_registered, sender, hospital_id, phone, code)
    _set_step(response, token)
    return NextStep(next="otp_and_pin")


@router.post("/patient/login", dependencies=[public])
def patient_login(
    body: PatientLoginIn, request: Request, response: Response, db: Db, step: StepToken = None
) -> NextStep:
    token = service.finish_patient_login(db, RequestInfo.of(request), step, body.otp, body.pin)
    return _set_session(response, token)


def _me(db: Db, principal: Principal) -> Me:
    return Me(
        kind=principal.kind,
        display_name=principal.display_name,
        hospital_name=db.get_one(Hospital, principal.hospital_id).name,
        roles=list(principal.roles),
        active_role=principal.active_role,
        locked=principal.locked,
        idle_limit_seconds=int(principal.idle_limit.total_seconds()),
        csrf_token=principal.csrf_token,
    )


@router.get("/me")
def me(principal: SignedInOrLocked, db: Db) -> Me:
    return _me(db, principal)


@router.post("/activity", status_code=status.HTTP_204_NO_CONTENT)
def activity(principal: SignedIn) -> None:
    """Sent while someone is typing or clicking, so a long form does not lock half-way."""


@router.post("/active-role", status_code=status.HTTP_204_NO_CONTENT)
def active_role(
    body: RoleIn, principal: SignedIn, request: Request, response: Response, db: Db
) -> None:
    token = service.choose_role(db, RequestInfo.of(request), principal, body.role)
    _set_session(response, token)


@router.post("/unlock", status_code=status.HTTP_204_NO_CONTENT)
def unlock(body: UnlockIn, principal: SignedInOrLocked, request: Request, db: Db) -> None:
    service.unlock(db, RequestInfo.of(request), principal, body.password.get_secret_value())


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(principal: SignedInOrLocked, request: Request, response: Response, db: Db) -> None:
    service.end_session(db, RequestInfo.of(request), principal, "logout")
    _clear_cookie(response, SESSION_COOKIE)
