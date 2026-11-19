from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.models import User, TimeEntry, Task, Workspace, Section, Subtask

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_tz(user: User) -> ZoneInfo:
    try:
        return ZoneInfo(user.timezone)
    except Exception:
        return ZoneInfo("UTC")


def _to_utc(dt: datetime | None) -> datetime | None:
    """Normalize legacy naive values and timezone-aware values to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_completed_on_day(dt: datetime | None, day_start: datetime, day_end: datetime) -> bool:
    return dt is not None and day_start <= dt < day_end


def _compute_progress(
    total_subtasks: int,
    completed_subtasks: int,
    completed_today: int,
    task_completed: bool | None,
    task_completed_at: datetime | None,
    day_start: datetime,
    day_end: datetime,
) -> tuple[float, float]:
    """Return (progress_before_today, progress_today) as percentages."""
    if total_subtasks:
        progress_before = max(0, completed_subtasks - completed_today) / total_subtasks * 100
        progress_today = completed_today / total_subtasks * 100
    else:
        completed_on_day = _is_completed_on_day(_to_utc(task_completed_at), day_start, day_end)
        progress_before = 0.0 if completed_on_day else (100.0 if task_completed else 0.0)
        progress_today = 100.0 if completed_on_day else 0.0
    return progress_before, progress_today


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/month")
async def monthly_analytics(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    first = date(year, month, 1)
    last = date(year, month, monthrange(year, month)[1])
    result = await db.execute(
        select(TimeEntry.local_date, func.sum(TimeEntry.duration_seconds))
        .where(TimeEntry.user_id == user.id, TimeEntry.local_date >= first, TimeEntry.local_date <= last)
        .group_by(TimeEntry.local_date).order_by(TimeEntry.local_date)
    )
    days = [{"date": day.isoformat(), "seconds": int(seconds or 0)} for day, seconds in result.all()]
    total = sum(d["seconds"] for d in days)
    return {"year": year, "month": month, "days": days, "total_seconds": total}


@router.get("/day")
async def daily_analytics(
    day: date = Query(default_factory=date.today),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    tz = _get_tz(user)
    day_start = datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc)
    day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)

    # 1. Tasks with time entries on the given day
    tasks_result = await db.execute(
        select(Task.id, Task.title, Task.estimated_minutes, Task.completed, Task.completed_at,
               Section.name, Section.color, Workspace.name)
        .join(TimeEntry, TimeEntry.task_id == Task.id)
        .join(Section, Section.id == Task.section_id)
        .join(Workspace, Workspace.id == Task.workspace_id)
        .where(TimeEntry.user_id == user.id, TimeEntry.local_date == day)
        .group_by(Task.id, Task.title, Task.estimated_minutes, Task.completed,
                 Task.completed_at, Section.name, Section.color, Workspace.name)
    )
    rows = tasks_result.all()
    task_ids = [r[0] for r in rows]

    if not task_ids:
        return {"date": day.isoformat(), "tasks": [], "total_seconds": 0}

    # 2. Batch: today's seconds per task
    today_secs_result = await db.execute(
        select(TimeEntry.task_id, func.sum(TimeEntry.duration_seconds))
        .where(TimeEntry.user_id == user.id, TimeEntry.local_date == day, TimeEntry.task_id.in_(task_ids))
        .group_by(TimeEntry.task_id)
    )
    today_secs = {tid: int(sec or 0) for tid, sec in today_secs_result.all()}

    # 3. Batch: total seconds per task
    total_secs_result = await db.execute(
        select(TimeEntry.task_id, func.sum(TimeEntry.duration_seconds))
        .where(TimeEntry.user_id == user.id, TimeEntry.task_id.in_(task_ids))
        .group_by(TimeEntry.task_id)
    )
    total_secs = {tid: int(sec or 0) for tid, sec in total_secs_result.all()}

    # 4. Batch: subtasks per task
    subtasks_result = await db.execute(
        select(Subtask.task_id, Subtask.completed, Subtask.completed_at)
        .where(Subtask.task_id.in_(task_ids))
    )
    subtasks_by_task: dict[int, list[tuple[bool, datetime | None]]] = {}
    for tid, completed, completed_at in subtasks_result.all():
        subtasks_by_task.setdefault(tid, []).append((completed, completed_at))

    # 5. Assemble
    by_task = []
    for task_id, title, estimate, task_completed, task_completed_at, section, color, workspace in rows:
        total_subtasks = len(subtasks_by_task.get(task_id, []))
        completed_subtasks = sum(1 for c, _ in subtasks_by_task.get(task_id, []) if c)
        completed_today = sum(
            1 for c, ca in subtasks_by_task.get(task_id, [])
            if c and _is_completed_on_day(_to_utc(ca), day_start, day_end)
        )
        progress_before, progress_today = _compute_progress(
            total_subtasks, completed_subtasks, completed_today,
            task_completed, task_completed_at, day_start, day_end,
        )
        by_task.append({
            "task_id": task_id,
            "title": title,
            "today_seconds": today_secs.get(task_id, 0),
            "estimated_minutes": estimate,
            "task_spent_seconds": total_secs.get(task_id, 0),
            "section_name": section,
            "section_color": color,
            "workspace_name": workspace,
            "completion_percent_before_today": round(progress_before, 1),
            "completion_percent_today": round(progress_today, 1),
            "completion_percent_total": round(progress_before + progress_today, 1),
        })

    by_task.sort(key=lambda x: x["today_seconds"], reverse=True)
    return {"date": day.isoformat(), "tasks": by_task, "total_seconds": sum(t["today_seconds"] for t in by_task)}
