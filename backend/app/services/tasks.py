from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Subtask, Task, User
from app.repositories.tasks import TaskRepository
from app.services.experience import ExperienceService
from app.services.priority import calculate_system_priority


class TaskRuleError(Exception):
    """A task operation violates a domain rule."""


class TaskService:
    """Business operations for completing tasks and updating subtasks."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.tasks = TaskRepository(db)
        self.experience = ExperienceService(db)

    async def complete_task(self, task: Task, user: User) -> Task:
        if not task.completed:
            if await self.tasks.has_open_subtasks(task.id):
                raise TaskRuleError("Complete all subtasks before completing the task")
            task.completed = True
            task.completed_at = datetime.now(timezone.utc)
            await self.experience.award_completed_task(
                task_id=task.id,
                user_id=user.id,
                complexity=task.complexity,
            )
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def update_subtask(
        self,
        *,
        subtask: Subtask,
        task: Task,
        user: User,
        data: dict,
    ) -> Subtask:
        if task.completed:
            raise TaskRuleError("Reopen the task before editing its subtasks")

        was_completed = subtask.completed
        if data.get("completed") is True:
            subtask.completed_at = datetime.now(timezone.utc)
        elif data.get("completed") is False:
            subtask.completed_at = None

        for key, value in data.items():
            setattr(subtask, key, value)

        if "estimated_minutes" in data:
            estimates = await self.tasks.get_subtask_estimates(task.id)
            task.estimated_minutes = max(task.estimated_minutes, sum(estimates))
            task.system_priority = calculate_system_priority(task)

        if data.get("completed") is True and not was_completed:
            await self.experience.award_completed_subtask(
                subtask_id=subtask.id,
                user_id=user.id,
            )

        await self.db.commit()
        await self.db.refresh(subtask)
        return subtask
