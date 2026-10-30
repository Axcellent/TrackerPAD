from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import ExperienceEvent


class ExperienceRepository:
    """Persistence operations for one-time experience awards."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_source(self, source_type: str, source_id: int) -> ExperienceEvent | None:
        result = await self.db.execute(
            select(ExperienceEvent).where(
                ExperienceEvent.source_type == source_type,
                ExperienceEvent.source_id == source_id,
            )
        )
        return result.scalar_one_or_none()

    def add(self, event: ExperienceEvent) -> None:
        self.db.add(event)
