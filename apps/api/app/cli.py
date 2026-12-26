"""Small command-line tools. Run them with: docker compose exec api python -m app.cli <command>"""

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

import pyotp
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_engine, set_hospital
from app.core.permissions import STAFF_ROLES, Role
from app.core.security import decrypt, hash_secret
from app.modules.models import Hospital, User, UserRole
from app.seed import seed


def _owner_session() -> Session:
    url = os.environ.get("DATABASE_OWNER_URL")
    if not url:
        sys.exit("Run this through the migrate service: docker compose run --rm migrate ...")
    return Session(create_engine(url, hide_parameters=True), expire_on_commit=False)


def run_seed(_: argparse.Namespace) -> None:
    s = get_settings()
    if s.pilot_mode or os.environ.get("SEED_SAMPLE_DATA", "true").lower() != "true":
        print("Sample data is turned off.")
        return
    with _owner_session() as db, db.begin():
        print(seed(db, s.hospital_code, s.local_dir))


def run_code(args: argparse.Namespace) -> None:
    """Stands in for an authenticator app, for sample users only."""
    s = get_settings()
    if s.pilot_mode or not args.username.endswith(".sample"):
        sys.exit("This works only for sample users while PILOT_MODE is off.")
    with Session(get_engine()) as db:
        db.execute(text("SELECT set_config('app.hospital_code', :c, true)"), {"c": s.hospital_code})
        hospital = db.scalars(select(Hospital).where(Hospital.code == s.hospital_code)).one()
        set_hospital(db, hospital.id)
        user = db.scalar(select(User).where(User.username == args.username))
        if user is None or user.totp_secret_encrypted is None:
            sys.exit("This user has no two-step login.")
        print(pyotp.TOTP(decrypt(user.totp_secret_encrypted, user.id)).now())


def run_create_user(args: argparse.Namespace) -> None:
    """For the first administrator. Later users are added on the admin screen (Phase 6)."""
    password = getpass.getpass("New password (at least 12 characters): ")
    if len(password) < 12:
        sys.exit("The password is too short.")
    with _owner_session() as db, db.begin():
        code = get_settings().hospital_code
        hospital = db.scalars(select(Hospital).where(Hospital.code == code)).one()
        user = User(
            hospital_id=hospital.id,
            username=args.username.lower(),
            display_name=args.name,
            password_hash=hash_secret(password),
        )
        db.add(user)
        db.flush()
        db.add_all(
            UserRole(hospital_id=hospital.id, user_id=user.id, role=Role(r)) for r in args.role
        )
    print("User created.")


def run_openapi(args: argparse.Namespace) -> None:
    from app.main import create_app

    text_out = json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n"
    if args.output == "-":
        sys.stdout.write(text_out)
    else:
        Path(args.output).write_text(text_out, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(required=True)
    commands.add_parser("seed").set_defaults(run=run_seed)

    code = commands.add_parser("code", help="current two-step code of a sample user")
    code.add_argument("username")
    code.set_defaults(run=run_code)

    create = commands.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("--name", required=True)
    create.add_argument("--role", action="append", required=True, choices=sorted(STAFF_ROLES))
    create.set_defaults(run=run_create_user)

    openapi = commands.add_parser("openapi", help="write the API description")
    openapi.add_argument("output", nargs="?", default="-")
    openapi.set_defaults(run=run_openapi)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
