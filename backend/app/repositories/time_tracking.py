from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Task, TimeEntry, TimerSession, User


class TimeTrackingRepository:
    """SQL queries and writes for timer sessions and persisted time entries."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_active_session(self, user_id: int) -> TimerSession | None:
        result = await self.db.execute(
            select(TimerSession)
            .where(TimerSession.user_id == user_id, TimerSession.status == "running")
            .order_by(TimerSession.started_at.desc())
            .limit(1)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_user(self, user_id: int) -> User | None:
        return await self.db.get(User, user_id)

    async def get_task(self, task_id: int) -> Task | None:
        return await self.db.get(Task, task_id)

    def add_time_entry(self, entry: TimeEntry) -> None:
        self.db.add(entry)

    def add_timer_session(self, session: TimerSession) -> None:
        self.db.add(session)

    async def list_entries_for_interval(
        self,
        *,
        task_id: int,
        user_id: int,
        started_at: datetime,
        ended_at: datetime,
    ) -> list[TimeEntry]:
        result = await self.db.execute(
            select(TimeEntry)
            .where(
                TimeEntry.task_id == task_id,
                TimeEntry.user_id == user_id,
                TimeEntry.started_at >= started_at,
                TimeEntry.ended_at <= ended_at,
            )
            .order_by(TimeEntry.started_at)
        )
        return list(result.scalars().all())
