from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from bhaashekali.config import Settings
from bhaashekali.storage.database import Database
from bhaashekali.storage.migrations import current_revision, head_revision


class CheckStatus(StrEnum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


class HealthCheck(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    status: CheckStatus
    message: str


class HealthReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: CheckStatus
    checks: tuple[HealthCheck, ...]


class HealthService:
    """Readiness checks. Messages never include paths or provider payloads."""

    def __init__(self, db: Database, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    def report(self) -> HealthReport:
        checks = (self._database(), self._migrations(), self._data_dir(), self._providers())
        worst = (
            CheckStatus.FAIL
            if any(c.status is CheckStatus.FAIL for c in checks)
            else CheckStatus.WARN
            if any(c.status is CheckStatus.WARN for c in checks)
            else CheckStatus.OK
        )
        return HealthReport(status=worst, checks=checks)

    def _database(self) -> HealthCheck:
        try:
            with self._db.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            return HealthCheck(name="database", status=CheckStatus.FAIL, message="not reachable")
        return HealthCheck(name="database", status=CheckStatus.OK, message="reachable")

    def _migrations(self) -> HealthCheck:
        try:
            current, head = current_revision(self._db.engine), head_revision()
        except Exception:
            return HealthCheck(name="migrations", status=CheckStatus.FAIL, message="unreadable")
        if current != head:
            return HealthCheck(name="migrations", status=CheckStatus.FAIL, message="not up to date")
        return HealthCheck(name="migrations", status=CheckStatus.OK, message="up to date")

    def _data_dir(self) -> HealthCheck:
        directory: Path = self._settings.data_dir
        probe = directory / ".write-test"
        try:
            directory.mkdir(parents=True, exist_ok=True)
            probe.write_text("ok")
            probe.unlink()
        except OSError:
            return HealthCheck(name="data_dir", status=CheckStatus.FAIL, message="not writable")
        return HealthCheck(name="data_dir", status=CheckStatus.OK, message="writable")

    def _providers(self) -> HealthCheck:
        m = self._settings.models
        if "fake" in (m.llm_provider, m.stt_provider, m.tts_provider):
            return HealthCheck(
                name="providers",
                status=CheckStatus.WARN,
                message="stand-in (fake) providers are active: for testing, not real tutoring",
            )
        return HealthCheck(name="providers", status=CheckStatus.OK, message="configured")
