from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Session


@dataclass
class SessionContext:
    record: Session
    transaction: AsyncSession
    created: bool

    def require_owned(self, owner_id: UUID) -> None:
        if owner_id != self.record.id:
            raise HTTPException(403)


def session_context(request: Request) -> SessionContext:
    context = getattr(request.state, "session_context", None)
    if not isinstance(context, SessionContext):
        raise HTTPException(401)
    return context
