from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, require_task_access
from app.db.session import get_db
from app.models.models import User, TimerSession
from app.repositories.tasks import TaskRepository
from app.schemas.schemas import TimerStartIn, TimerOut, ManualEntryIn, TimeEntryOut
from app.services.time_tracking import (
    NoActiveTimerError, as_utc, create_timer_session, get_active_timer,
    save_manual_time, stop_timer_session,
)

router = APIRouter(prefix="/time", tags=["time tracking"])


def timer_payload(session: TimerSession) -> TimerOut:
    started = as_utc(session.started_at)
    elapsed = max(0, int((datetime.now(timezone.utc) - started).total_seconds()))
    remaining = max(0, session.planned_seconds - elapsed) if session.mode == "countdown" and session.planned_seconds is not None else None
    return TimerOut(
        id=session.id, task_id=session.task_id, subtask_id=session.subtask_id, mode=session.mode,
        started_at=started, planned_seconds=session.planned_seconds,
        elapsed_seconds=elapsed, remaining_seconds=remaining,
    )


@router.get("/timer/active", response_model=TimerOut | None)
async def active_timer(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    session = await get_active_timer(db, user.id)
    return timer_payload(session) if session else None


@router.post("/timer/start", response_model=TimerOut, status_code=201)
async def start_timer(payload: TimerStartIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    current = await get_active_timer(db, user.id)
    if current:
        raise HTTPException(409, "You already have a running timer. Stop it before starting another one.")
    task = await TaskRepository(db).get_task(payload.task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user, edit=True)
    if task.completed:
        raise HTTPException(409, "Reopen the task before tracking more time")
    if payload.subtask_id is not None:
        subtask = await TaskRepository(db).get_subtask(payload.subtask_id)
        if subtask is None or subtask.task_id != task.id:
            raise HTTPException(400, "Subtask does not belong to this task")
        if subtask.completed:
            raise HTTPException(409, "Cannot track time against a completed subtask")
    if payload.mode == "countdown" and payload.planned_seconds is None:
        raise HTTPException(422, "planned_seconds is required for countdown mode")
    session = await create_timer_session(
        db,
        task_id=task.id,
        subtask_id=payload.subtask_id,
        user_id=user.id,
        mode=payload.mode,
        planned_seconds=payload.planned_seconds,
    )
    return timer_payload(session)


@router.post("/timer/stop", response_model=list[TimeEntryOut])
async def stop_timer(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return await stop_timer_session(db, user)
    except NoActiveTimerError as error:
        raise HTTPException(404, "No running timer") from error


@router.post("/manual", response_model=list[TimeEntryOut], status_code=201)
async def add_manual_entry(payload: ManualEntryIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(payload.task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user, edit=True)
    if task.completed:
        raise HTTPException(409, "Reopen the task before adding time")
    if payload.subtask_id is not None:
        subtask = await TaskRepository(db).get_subtask(payload.subtask_id)
        if subtask is None or subtask.task_id != task.id:
            raise HTTPException(400, "Subtask does not belong to this task")

    try:
        return await save_manual_time(
            db,
            task=task,
            user=user,
            started_at=payload.started_at,
            ended_at=payload.ended_at,
            subtask_id=payload.subtask_id,
            note=payload.note,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
