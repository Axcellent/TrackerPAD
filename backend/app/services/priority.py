from datetime import date, datetime
from zoneinfo import ZoneInfo
from app.core.config import settings
from app.models.models import Task

RANK = {"green": 1, "yellow": 2, "red": 3}
USER_FLOOR = {"low": "green", "medium": "yellow", "high": "red"}
COMPLEXITY_MULTIPLIER = {1: 0.80, 2: 1.00, 3: 1.00, 4: 1.15, 5: 1.30}


def calculate_effort_minutes(task: Task) -> int:
    """Estimate effort after applying the project's complexity coefficient."""
    coefficient = COMPLEXITY_MULTIPLIER.get(task.complexity, 1.0)
    return max(0, int(task.estimated_minutes * coefficient + 0.5))


def calculate_system_priority(task: Task, today: date | None = None) -> str:
    """Return red/yellow/green. System priority never drops below the user's priority."""
    if today is None:
        try:
            today = datetime.now(ZoneInfo(settings.default_timezone)).date()
        except Exception:
            today = date.today()
    priority = USER_FLOOR.get(task.user_priority, "yellow")
    if task.deadline is not None:
        days_left = max(1, (task.deadline - today).days)
        effective_hours = calculate_effort_minutes(task) / 60
        hours_per_day = effective_hours / days_left
        if task.deadline < today:
            candidate = "red"
        elif hours_per_day >= 3:
            candidate = "red"
        elif hours_per_day >= 2:
            candidate = "yellow"
        else:
            candidate = "green"
        if RANK[candidate] > RANK[priority]:
            priority = candidate
    return priority
