from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Task, TimeEntry, TimerSession, User
from app.repositories.time_tracking import TimeTrackingRepository
from app.services.experience import ExperienceService


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


async def persist_split_entries(
    db: AsyncSession,
    *,
    task: Task,
    user: User,
    started_at: datetime,
    ended_at: datetime,
    subtask_id: int | None,
    source: str,
    note: str = "",
) -> int:
    """Split a UTC work interval at the user's local midnight boundaries."""
    start_utc, end_utc = as_utc(started_at), as_utc(ended_at)
    if end_utc <= start_utc:
        raise ValueError("The end of a time interval must be later than its start")
    try:
        tz = ZoneInfo(user.timezone)
    except Exception:
        tz = ZoneInfo("UTC")

    repository = TimeTrackingRepository(db)
    cursor = start_utc
    total = 0
    while cursor < end_utc:
        local_cursor = cursor.astimezone(tz)
        next_local_midnight = datetime.combine(
            local_cursor.date() + timedelta(days=1), time.min, tzinfo=tz
        )
        boundary_utc = next_local_midnight.astimezone(timezone.utc)
        piece_end = min(end_utc, boundary_utc)
        seconds = max(1, int((piece_end - cursor).total_seconds()))
        local_day = cursor.astimezone(tz).date()
        repository.add_time_entry(
            TimeEntry(
                task_id=task.id,
                subtask_id=subtask_id,
                user_id=user.id,
                started_at=cursor,
                ended_at=piece_end,
                local_date=local_day,
                duration_seconds=seconds,
                source=source,
                note=note,
            )
        )
        total += seconds
        cursor = piece_end

    task.spent_seconds += total
    return total


async def get_active_timer(
    db: AsyncSession,
    user_id: int,
    auto_stop_expired: bool = True,
) -> TimerSession | None:
    repository = TimeTrackingRepository(db)
    session = await repository.get_active_session(user_id)
    if (
        auto_stop_expired
        and session
        and session.mode == "countdown"
        and session.planned_seconds is not None
    ):
        started = as_utc(session.started_at)
        planned_end = started + timedelta(seconds=session.planned_seconds)
        now = datetime.now(timezone.utc)
        if now >= planned_end:
            user = await repository.get_user(user_id)
            task = await repository.get_task(session.task_id)
            session.status = "stopped"
            session.stopped_at = planned_end
            if user is not None and task is not None:
                seconds = await persist_split_entries(
                    db,
                    task=task,
                    user=user,
                    started_at=started,
                    ended_at=planned_end,
                    subtask_id=session.subtask_id,
                    source="timer",
                )
                await ExperienceService(db).award_timer_minutes(
                    timer_id=session.id,
                    user_id=user_id,
                    duration_seconds=seconds,
                )
            await db.commit()
            return None
    return session


class NoActiveTimerError(Exception):
    """Raised when a user attempts to stop a timer that is not running."""


async def create_timer_session(
    db: AsyncSession,
    *,
    task_id: int,
    subtask_id: int | None,
    user_id: int,
    mode: str,
    planned_seconds: int | None,
) -> TimerSession:
    session = TimerSession(
        task_id=task_id,
        subtask_id=subtask_id,
        user_id=user_id,
        mode=mode,
        started_at=datetime.now(timezone.utc),
        planned_seconds=planned_seconds,
        status="running",
    )
    TimeTrackingRepository(db).add_timer_session(session)
    await db.commit()
    await db.refresh(session)
    return session


async def stop_timer_session(db: AsyncSession, user: User) -> list[TimeEntry]:
    repository = TimeTrackingRepository(db)
    session = await get_active_timer(db, user.id, auto_stop_expired=False)
    if session is None:
        raise NoActiveTimerError

    task = await repository.get_task(session.task_id)
    if task is None:
        raise NoActiveTimerError

    now = datetime.now(timezone.utc)
    started = as_utc(session.started_at)
    end = now
    if session.mode == "countdown" and session.planned_seconds is not None:
        end = min(now, started + timedelta(seconds=session.planned_seconds))

    session.stopped_at = now
    session.status = "stopped"
    if end <= started:
        await db.commit()
        return []

    seconds = await persist_split_entries(
        db,
        task=task,
        user=user,
        started_at=started,
        ended_at=end,
        subtask_id=session.subtask_id,
        source="timer",
    )
    await ExperienceService(db).award_timer_minutes(
        timer_id=session.id,
        user_id=user.id,
        duration_seconds=seconds,
    )
    await db.commit()
    return await repository.list_entries_for_interval(
        task_id=task.id,
        user_id=user.id,
        started_at=started,
        ended_at=end,
    )


async def save_manual_time(
    db: AsyncSession,
    *,
    task: Task,
    user: User,
    started_at: datetime,
    ended_at: datetime,
    subtask_id: int | None,
    note: str,
) -> list[TimeEntry]:
    start, end = as_utc(started_at), as_utc(ended_at)
    await persist_split_entries(
        db,
        task=task,
        user=user,
        started_at=start,
        ended_at=end,
        subtask_id=subtask_id,
        source="manual",
        note=note,
    )
    await db.commit()
    return await TimeTrackingRepository(db).list_entries_for_interval(
        task_id=task.id,
        user_id=user.id,
        started_at=start,
        ended_at=end,
    )
