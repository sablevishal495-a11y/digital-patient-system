"""Sending one-time codes to patients.

A real SMS provider plugs in here before a pilot. Until then codes go to a local file, which is
only allowed while PILOT_MODE is off.
"""

from datetime import UTC, datetime
from typing import Protocol

from app.core.config import get_settings


class OtpSender(Protocol):
    def send(self, phone: str, code: str) -> None: ...


class LocalFileOtpSender:
    """Adds the code to .local/otp-outbox.txt. Sample data only; nothing leaves this computer."""

    def send(self, phone: str, code: str) -> None:
        folder = get_settings().local_dir
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "otp-outbox.txt").open("a", encoding="utf-8") as outbox:
            outbox.write(f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S} UTC  {phone}  {code}\n")


def get_otp_sender() -> OtpSender:
    return LocalFileOtpSender()
