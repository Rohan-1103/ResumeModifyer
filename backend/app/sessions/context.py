from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import LOGGER
from app.db.models import Session


@dataclass
class SessionContext:
    record: Session
    transaction: AsyncSession
    created: bool
    after_commit: list[Callable[[], Awaitable[None]]] = field(default_factory=list)
    after_rollback: list[Callable[[], Awaitable[None]]] = field(default_factory=list)

    async def finish(self, committed: bool) -> None:
        for effect in self.after_commit if committed else self.after_rollback:
            try:
                await effect()
            except Exception:
                LOGGER.error("storage_cleanup_pending", extra={"event": "storage_cleanup_pending"})

    def require_owned(self, owner_id: UUID) -> None:
        if owner_id != self.record.id:
            raise HTTPException(403)


def session_context(request: Request) -> SessionContext:
    context = getattr(request.state, "session_context", None)
    if not isinstance(context, SessionContext):
        raise HTTPException(401)
    return context
