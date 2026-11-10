from __future__ import annotations

from datetime import datetime, timezone
from math import ceil

from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import ExperienceEvent
from app.repositories.experience import ExperienceRepository
from app.repositories.users import UserRepository


BASE_RANK_STEP = 100
RANK_STEP_MULTIPLIER = 1.5


def rank_for_experience(experience: int) -> int:
    """Return rank using 100 XP for the first promotion, then 1.5x per rank."""
    rank = 1
    remaining = max(0, experience)
    step = BASE_RANK_STEP
    while remaining >= step:
        remaining -= step
        rank += 1
        step = ceil(step * RANK_STEP_MULTIPLIER)
    return rank


class ExperienceService:
    """Business rules for awarding XP and recalculating the cosmetic rank."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)
        self.events = ExperienceRepository(db)

    async def award(
        self,
        *,
        user_id: int,
        source_type: str,
        source_id: int,
        amount: int,
    ) -> int:
        """Award XP once per source. Returns the amount actually awarded."""
        if amount <= 0:
            return 0

        # Serialize rewards for one user. The unique DB constraint on source_type/source_id
        # is a second guard against duplicate awards from concurrent requests.
        user = await self.users.get_by_id_for_update(user_id)
        if user is None:
            return 0
        values = {
            "user_id": user_id,
            "source_type": source_type,
            "source_id": source_id,
            "amount": amount,
            "created_at": datetime.now(timezone.utc),
        }
        if self.db.bind is not None and self.db.bind.dialect.name == "postgresql":
            statement = (
                postgresql_insert(ExperienceEvent)
                .values(**values)
                .on_conflict_do_nothing(constraint="uq_experience_source")
                .returning(ExperienceEvent.id)
            )
            inserted_id = (await self.db.execute(statement)).scalar_one_or_none()
            if inserted_id is None:
                return 0
        else:
            # Keep the repository usable with SQLite in local unit tests.
            existing = await self.events.get_by_source(source_type, source_id)
            if existing is not None:
                return 0
            self.events.add(ExperienceEvent(**values))
            await self.db.flush()

        user.experience += amount
        user.rank_level = rank_for_experience(user.experience)
        await self.db.flush()
        return amount

    async def award_completed_task(self, *, task_id: int, user_id: int, complexity: int) -> int:
        # Task complexity is already constrained by the API to the range 1..5.
        return await self.award(
            user_id=user_id,
            source_type="task",
            source_id=task_id,
            amount=max(1, min(5, complexity)) * 100,
        )

    async def award_completed_subtask(self, *, subtask_id: int, user_id: int) -> int:
        return await self.award(
            user_id=user_id,
            source_type="subtask",
            source_id=subtask_id,
            amount=10,
        )

    async def award_timer_minutes(self, *, timer_id: int, user_id: int, duration_seconds: int) -> int:
        return await self.award(
            user_id=user_id,
            source_type="timer",
            source_id=timer_id,
            amount=max(0, duration_seconds // 60),
        )
