from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Subtask, Tag, Task, TaskTag, TimeEntry


class TaskRepository:
    """Database access for tasks, subtasks, tags and their time history."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_task(self, task_id: int) -> Task | None:
        return await self.db.get(Task, task_id)

    async def get_subtask(self, subtask_id: int) -> Subtask | None:
        return await self.db.get(Subtask, subtask_id)

    async def list_subtasks(self, task_id: int) -> list[Subtask]:
        result = await self.db.execute(
            select(Subtask)
            .where(Subtask.task_id == task_id)
            .order_by(Subtask.position, Subtask.id)
        )
        return list(result.scalars().all())

    async def has_open_subtasks(self, task_id: int) -> bool:
        result = await self.db.execute(
            select(Subtask.id)
            .where(Subtask.task_id == task_id, Subtask.completed.is_(False))
            .limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def get_subtask_estimates(self, task_id: int) -> list[int]:
        result = await self.db.execute(
            select(Subtask.estimated_minutes).where(Subtask.task_id == task_id)
        )
        return list(result.scalars().all())

    async def list_tags(self, task_id: int) -> list[Tag]:
        result = await self.db.execute(
            select(Tag)
            .join(TaskTag, TaskTag.tag_id == Tag.id)
            .where(TaskTag.task_id == task_id)
        )
        return list(result.scalars().all())

    async def validate_tags(self, workspace_id: int, tag_ids: list[int]) -> bool:
        if not tag_ids:
            return True
        result = await self.db.execute(
            select(Tag.id).where(
                Tag.workspace_id == workspace_id,
                Tag.id.in_(tag_ids),
            )
        )
        return set(result.scalars().all()) == set(tag_ids)

    async def replace_tags(self, task_id: int, tag_ids: list[int]) -> None:
        await self.db.execute(delete(TaskTag).where(TaskTag.task_id == task_id))
        for tag_id in set(tag_ids):
            self.db.add(TaskTag(task_id=task_id, tag_id=tag_id))

    async def list_time_entries(self, task_id: int, user_id: int) -> list[TimeEntry]:
        result = await self.db.execute(
            select(TimeEntry)
            .where(TimeEntry.task_id == task_id, TimeEntry.user_id == user_id)
            .order_by(TimeEntry.started_at.desc())
        )
        return list(result.scalars().all())

    async def list_task_time_entries(self, task_id: int) -> list[TimeEntry]:
        result = await self.db.execute(
            select(TimeEntry)
            .options(selectinload(TimeEntry.user))
            .where(TimeEntry.task_id == task_id)
            .order_by(TimeEntry.started_at.desc())
        )
        return list(result.scalars().all())
