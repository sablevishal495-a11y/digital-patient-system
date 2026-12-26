"""Database access. Every transaction is limited to one hospital.

`set_hospital` sets a value that lasts for the current transaction only. The row-level
security policies compare every row with it, so a query that forgets its hospital filter
returns nothing instead of another hospital's data.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import DateTime, Engine, ForeignKey, Text, Uuid, create_engine, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core.config import get_settings


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), UUID: Uuid(), str: Text()}  # noqa: RUF012


class IdMixin:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class HospitalOwned(IdMixin, TimestampMixin):
    hospital_id: Mapped[UUID]


def hospital_fk(table: str) -> ForeignKey:
    return ForeignKey("hospitals.id", name=f"fk_{table}_hospital")


@lru_cache
def get_engine() -> Engine:
    # hide_parameters keeps personal data out of database error messages.
    return create_engine(get_settings().database_url, pool_pre_ping=True, hide_parameters=True)


def set_hospital(db: Session, hospital_id: UUID) -> None:
    db.execute(text("SELECT set_config('app.hospital_id', :id, true)"), {"id": str(hospital_id)})


def get_db() -> Iterator[Session]:
    db = Session(get_engine(), expire_on_commit=False)
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


# scope="function" commits before the answer is sent. The user is never told that something
# was saved when it was not.
Db = Annotated[Session, Depends(get_db, scope="function")]


@contextmanager
def separate_transaction(hospital_id: UUID) -> Iterator[Session]:
    """For records that must survive when the request itself fails, such as a denied access."""
    with Session(get_engine(), expire_on_commit=False) as db, db.begin():
        set_hospital(db, hospital_id)
        yield db
