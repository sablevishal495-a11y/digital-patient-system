from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from redis.exceptions import RedisError
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.access import public
from app.core.config import get_settings
from app.core.db import Db
from app.core.errors import AppError
from app.core.ratelimit import get_redis
from app.modules.hospitals.models import Hospital

router = APIRouter(tags=["system"])


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class PublicConfig(BaseModel):
    hospital_name: str
    pilot_mode: bool


@router.get("/health/live", dependencies=[public])
def live() -> Health:
    return Health()


@router.get("/health/ready", dependencies=[public])
def ready(db: Db) -> Health:
    try:
        db.execute(text("SELECT 1"))
        get_redis().ping()
    except (SQLAlchemyError, RedisError) as exc:
        raise AppError("service_unavailable") from exc
    return Health()


@router.get("/public/config", dependencies=[public])
def public_config(db: Db) -> PublicConfig:
    """What the login page may show before anyone logs in."""
    s = get_settings()
    db.execute(text("SELECT set_config('app.hospital_code', :c, true)"), {"c": s.hospital_code})
    name = db.scalar(select(Hospital.name).where(Hospital.code == s.hospital_code))
    if name is None:
        raise AppError("service_unavailable")
    return PublicConfig(hospital_name=name, pilot_mode=s.pilot_mode)
