import hashlib
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.db.models import Session
from app.db.repositories import SessionStore


def utc_now() -> datetime:
    return datetime.now(UTC)


class InvalidSession(Exception):
    pass


class SessionExpired(Exception):
    pass


def hash_token(token: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_-]{43}", token) is None:
        raise InvalidSession
    return hashlib.sha256(token.encode("ascii")).hexdigest()


@dataclass
class SessionAccess:
    record: Session
    new_token: str | None = field(default=None, repr=False)


class SessionService:
    def __init__(
        self,
        repository: SessionStore,
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.repository = repository
        self.settings = settings
        self.clock = clock

    def absolute_expiry(self, record: Session) -> datetime:
        return record.created_at + timedelta(hours=self.settings.session_absolute_ttl_hours)

    async def create(self) -> SessionAccess:
        token = secrets.token_urlsafe(32)
        now = self.clock()
        record = Session(
            token_hash=hash_token(token),
            created_at=now,
            last_activity_at=now,
            expires_at=now + timedelta(hours=self.settings.session_inactivity_ttl_hours),
            status="active",
        )
        return SessionAccess(await self.repository.add(record), token)

    async def restore(self, token: str) -> SessionAccess:
        record = await self.repository.find_locked(hash_token(token))
        if record is None:
            raise InvalidSession
        now = self.clock()  # After the row lock: queued requests cannot renew expired sessions.
        absolute = self.absolute_expiry(record)
        idle = timedelta(hours=self.settings.session_inactivity_ttl_hours)
        if record.status != "active" or now >= min(
            record.expires_at, record.last_activity_at + idle, absolute
        ):
            raise SessionExpired
        record.last_activity_at = max(now, record.last_activity_at)
        record.expires_at = min(record.last_activity_at + idle, absolute)
        await self.repository.flush()
        return SessionAccess(record)
