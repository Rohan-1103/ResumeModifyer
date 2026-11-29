from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core.config import Settings
from app.core.responses import response
from app.db.models import Resume, Workflow
from app.db.repositories import SessionRepository
from app.sessions.context import session_context
from app.sessions.service import SessionService
from app.uploads.cleanup import drain, enqueue_session_files

router = APIRouter(prefix="/sessions", tags=["sessions"])


async def workspace_response(request: Request) -> JSONResponse:
    context = session_context(request)
    record = context.record
    transaction = context.transaction
    resume = (
        await transaction.execute(
            select(Resume.id, Resume.revision).where(
                Resume.session_id == record.id, Resume.is_active.is_(True)
            )
        )
    ).one_or_none()
    workflow = (
        await transaction.execute(
            select(Workflow.id, Workflow.jd_id, Workflow.mode, Workflow.state).where(
                Workflow.session_id == record.id, Workflow.is_active.is_(True)
            )
        )
    ).one_or_none()
    settings: Settings = request.app.state.settings
    service = SessionService(SessionRepository(transaction), settings)
    return response(
        request,
        status=201 if context.created else 200,
        data={
            "created": context.created,
            "session": {
                "id": str(record.id),
                "created_at": record.created_at.isoformat(),
                "last_activity_at": record.last_activity_at.isoformat(),
                "expires_at": record.expires_at.isoformat(),
                "absolute_expires_at": service.absolute_expiry(record).isoformat(),
            },
            "workspace": {
                "resume_id": str(resume.id) if resume else None,
                "document_revision": resume.revision if resume else None,
                "workflow_id": str(workflow.id) if workflow else None,
                "jd_id": str(workflow.jd_id)
                if workflow
                else (str(record.selected_jd_id) if record.selected_jd_id else None),
                "mode": workflow.mode if workflow else None,
                "state": workflow.state if workflow else None,
            },
        },
    )


router.add_api_route("", workspace_response, methods=["POST"])
router.add_api_route("/me", workspace_response, methods=["GET"])


@router.delete("/me")
async def reset_session(request: Request) -> JSONResponse:
    context = session_context(request)
    await enqueue_session_files(context.transaction, context.record.id)
    context.after_commit.append(
        lambda: drain(request.app.state.database, request.app.state.storage)
    )
    await SessionRepository(context.transaction).delete(context.record.id)
    return response(request, data={"reset": True})
