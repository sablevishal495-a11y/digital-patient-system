"""All settings come from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Start-up errors must not print the value of a badly set secret.
    model_config = SettingsConfigDict(extra="ignore", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "development"
    pilot_mode: bool = False
    app_origin: str = "http://localhost:8080"
    hospital_code: str = "SAMPLE"

    database_url: str
    redis_url: str
    secret_key: SecretStr
    field_encryption_key: SecretStr

    # "local_file" writes one-time codes to a file on this computer. It is for sample data only.
    otp_sender: Literal["local_file"] = "local_file"
    local_dir: Path = Path("/app/.local")

    session_hours: int = 12
    # Shared counters (ward boy, records, nurse, store) lock sooner than personal computers.
    lock_minutes_shared: int = 5
    lock_minutes_personal: int = 10
    patient_idle_minutes: int = 10

    login_max_failures: int = 5
    login_lock_minutes: int = 15
    pin_max_failures: int = 10
    pin_lock_hours: int = 24
    login_step_minutes: int = 5

    login_per_ip_per_minute: int = 30
    login_per_user_per_5_minutes: int = 15
    otp_per_phone_per_10_minutes: int = 3
    otp_per_ip_per_10_minutes: int = 20

    argon2_time_cost: int = 3
    argon2_memory_kib: int = 65536
    argon2_parallelism: int = 4

    @field_validator("secret_key", "field_encryption_key")
    @classmethod
    def _must_be_32_random_bytes(cls, value: SecretStr) -> SecretStr:
        try:
            ok = len(bytes.fromhex(value.get_secret_value())) == 32
        except ValueError:
            ok = False
        if not ok:
            raise ValueError("must be 64 hexadecimal characters; run infra/scripts/setup")
        return value

    @model_validator(mode="after")
    def _pilot_needs_real_protection(self) -> Settings:
        if self.pilot_mode:
            if not self.app_origin.startswith("https://"):
                raise ValueError("PILOT_MODE needs an https:// APP_ORIGIN")
            if self.otp_sender == "local_file":
                raise ValueError("PILOT_MODE needs a real OTP sender; none is built yet")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
