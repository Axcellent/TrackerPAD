from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.models import Task
from app.services.priority import calculate_system_priority

scheduler = AsyncIOScheduler(timezone="UTC")


async def recalculate_priorities() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Task).where(Task.completed.is_(False)))
        tasks = result.scalars().all()
        changed = False
        for task in tasks:
            value = calculate_system_priority(task)
            if task.system_priority != value:
                task.system_priority = value
                changed = True
        if changed:
            await db.commit()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(recalculate_priorities, "cron", minute=0, id="priority-recalculation", replace_existing=True)
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
