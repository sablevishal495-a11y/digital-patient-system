from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from app.core.permissions import Role

Password = Annotated[SecretStr, Field(min_length=1, max_length=200)]
SixDigits = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(Input):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    password: Password


class CodeIn(Input):
    code: SixDigits


class UnlockIn(Input):
    password: Password


class RoleIn(Input):
    role: Role


class PatientOtpIn(Input):
    phone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=20)]


class PatientLoginIn(Input):
    otp: SixDigits
    pin: SixDigits


class NextStep(BaseModel):
    """What the login page should show next."""

    next: Literal["code", "set_up_code", "done", "otp_and_pin"]


class TwoStepSetup(BaseModel):
    secret: str
    qr_image: str


class Me(BaseModel):
    kind: Literal["staff", "patient"]
    display_name: str
    hospital_name: str
    roles: list[Role]
    active_role: Role | None
    locked: bool
    idle_limit_seconds: int
    csrf_token: str
