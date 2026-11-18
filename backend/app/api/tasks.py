from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, delete, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, require_task_access, require_workspace_member, ensure_workspace_user
from app.db.session import get_db
from app.models.models import User, Workspace, WorkspaceMember, Section, SectionMember, Task, Subtask, Tag, TaskTag, TaskDependency, TimeEntry
from app.schemas.schemas import TaskCreate, TaskUpdate, TaskOut, SubtaskCreate, SubtaskUpdate, SubtaskOut, TagCreate, TagOut, TimeEntryOut
from app.services.priority import calculate_system_priority, calculate_effort_minutes
from app.repositories.tasks import TaskRepository
from app.services.tasks import TaskService, TaskRuleError

router = APIRouter(tags=["tasks"])


async def make_task_out(db: AsyncSession, task: Task, include_context: bool = False) -> TaskOut:
    repository = TaskRepository(db)
    subtasks = await repository.list_subtasks(task.id)
    tags = await repository.list_tags(task.id)
    workspace_name = section_name = None
    if include_context:
        workspace = await db.get(Workspace, task.workspace_id)
        section = await db.get(Section, task.section_id)
        workspace_name = workspace.name if workspace else None
        section_name = section.name if section else None
    return TaskOut(
        id=task.id, workspace_id=task.workspace_id, section_id=task.section_id,
        title=task.title, description_md=task.description_md, completed=task.completed,
        created_by=task.created_by, curator_id=task.curator_id, assignee_id=task.assignee_id,
        user_priority=task.user_priority, system_priority=task.system_priority,
        complexity=task.complexity, estimated_minutes=task.estimated_minutes,
        calculated_minutes=calculate_effort_minutes(task),
        spent_seconds=task.spent_seconds, deadline=task.deadline, position=task.position,
        subtasks=subtasks, tags=tags, workspace_name=workspace_name, section_name=section_name,
        completed_subtasks=sum(1 for item in subtasks if item.completed), total_subtasks=len(subtasks),
    )


async def validate_tags(db: AsyncSession, workspace_id: int, tag_ids: list[int], user_id: int) -> None:
    if not await TaskRepository(db).validate_tags(workspace_id, tag_ids):
        raise HTTPException(400, "One or more tags do not belong to this workspace")


async def replace_task_tags(db: AsyncSession, task_id: int, tag_ids: list[int]) -> None:
    await TaskRepository(db).replace_tags(task_id, tag_ids)


@router.get("/workspaces/{workspace_id}/tasks", response_model=list[TaskOut])
async def list_workspace_tasks(
    workspace_id: int, section_id: int | None = None,
    priority: str | None = Query(default=None, pattern="^(red|yellow|green)$"),
    search: str | None = None, include_completed: bool = False,
    deadline_from: date | None = None, deadline_to: date | None = None,
    complexity_min: int | None = Query(default=None, ge=1, le=5),
    complexity_max: int | None = Query(default=None, ge=1, le=5),
    include_tag_ids: list[int] | None = Query(default=None),
    exclude_tag_ids: list[int] | None = Query(default=None),
    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user),
):
    role = await require_workspace_member(db, workspace_id, user.id)
    stmt = select(Task).where(Task.workspace_id == workspace_id)
    if role == "user":
        section_participants = select(SectionMember.section_id).where(SectionMember.user_id == user.id, SectionMember.role == "participant")
        stmt = stmt.where(or_(Task.assignee_id == user.id, Task.curator_id == user.id, Task.created_by == user.id, Task.section_id.in_(section_participants)))
    if section_id is not None:
        stmt = stmt.where(Task.section_id == section_id)
    if priority:
        stmt = stmt.where(Task.system_priority == priority)
    if not include_completed:
        stmt = stmt.where(Task.completed.is_(False))
    if search:
        stmt = stmt.where(Task.title.ilike(f"%{search.strip()}%"))
    if deadline_from:
        stmt = stmt.where(Task.deadline >= deadline_from)
    if deadline_to:
        stmt = stmt.where(Task.deadline <= deadline_to)
    if complexity_min is not None:
        stmt = stmt.where(Task.complexity >= complexity_min)
    if complexity_max is not None:
        stmt = stmt.where(Task.complexity <= complexity_max)
    if include_tag_ids:
        for tag_id in include_tag_ids:
            stmt = stmt.where(Task.id.in_(select(TaskTag.task_id).where(TaskTag.tag_id == tag_id)))
    if exclude_tag_ids:
        stmt = stmt.where(~Task.id.in_(select(TaskTag.task_id).where(TaskTag.tag_id.in_(exclude_tag_ids))))
    stmt = stmt.order_by(Task.completed.asc(), Task.position, Task.deadline.is_(None), Task.deadline, Task.id)
    result = await db.execute(stmt)
    return [await make_task_out(db, task) for task in result.scalars().all()]


@router.get("/tasks/pad", response_model=list[TaskOut])
async def list_pad_tasks(
    limit: int = Query(default=40, ge=1, le=200), offset: int = Query(default=0, ge=0),
    include_completed: bool = True, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user),
):
    elevated_result = await db.execute(select(WorkspaceMember.workspace_id).where(
        WorkspaceMember.user_id == user.id, WorkspaceMember.role.in_(["owner", "moderator", "participant"])
    ))
    workspace_ids = set(elevated_result.scalars().all())
    owned_result = await db.execute(select(Workspace.id).where(Workspace.owner_id == user.id))
    workspace_ids.update(owned_result.scalars().all())
    
    section_participant_ids = select(SectionMember.section_id).join(
        Section, Section.id == SectionMember.section_id
    ).join(
        WorkspaceMember, WorkspaceMember.workspace_id == Section.workspace_id
    ).where(
        SectionMember.user_id == user.id,
        SectionMember.role == "participant",
        WorkspaceMember.user_id == user.id,
    )
    assigned_result = await db.execute(
        select(Task.id).join(WorkspaceMember, WorkspaceMember.workspace_id == Task.workspace_id).where(
            WorkspaceMember.user_id == user.id,
            (Task.assignee_id == user.id) | (Task.curator_id == user.id) | (Task.created_by == user.id),
        )
    )
    assigned_ids = assigned_result.scalars().all()
    filters = []
    if workspace_ids:
        filters.append(Task.workspace_id.in_(workspace_ids))
    filters.append(Task.section_id.in_(section_participant_ids))
    if assigned_ids:
        filters.append(Task.id.in_(assigned_ids))
    if not filters:
        return []
    from sqlalchemy import or_, case
    stmt = select(Task).where(or_(*filters))
    if not include_completed:
        stmt = stmt.where(Task.completed.is_(False))
    priority_order = case((Task.system_priority == "red", 0), (Task.system_priority == "yellow", 1), else_=2)
    stmt = stmt.order_by(Task.completed.asc(), priority_order, Task.deadline.is_(None), Task.deadline, Task.id).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return [await make_task_out(db, task, include_context=True) for task in result.scalars().all()]


@router.post("/workspaces/{workspace_id}/tasks", response_model=TaskOut, status_code=201)
async def create_task(workspace_id: int, payload: TaskCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    role = await require_workspace_member(db, workspace_id, user.id)
    section = await db.get(Section, payload.section_id)
    if section is None or section.workspace_id != workspace_id:
        raise HTTPException(400, "Section does not belong to this workspace")
    section_role_result = await db.execute(select(SectionMember.role).where(
        SectionMember.section_id == payload.section_id, SectionMember.user_id == user.id
    ))
    section_role = section_role_result.scalar_one_or_none()
    if role not in {"owner", "moderator", "participant"} and section_role != "participant":
        raise HTTPException(403, "Only workspace or section participants, moderators or the owner can create tasks")
    for member_id in (payload.curator_id, payload.assignee_id):
        if member_id is not None:
            await ensure_workspace_user(db, workspace_id, member_id)
    await validate_tags(db, workspace_id, payload.tag_ids, user.id)
    task = Task(
        workspace_id=workspace_id, section_id=payload.section_id, title=payload.title.strip(),
        description_md=payload.description_md, created_by=user.id, curator_id=payload.curator_id,
        assignee_id=payload.assignee_id, user_priority=payload.user_priority,
        complexity=payload.complexity, estimated_minutes=payload.estimated_minutes,
        deadline=payload.deadline,
    )
    task.system_priority = calculate_system_priority(task)
    db.add(task)
    await db.flush()
    for tag_id in set(payload.tag_ids):
        db.add(TaskTag(task_id=task.id, tag_id=tag_id))
    await db.commit()
    await db.refresh(task)
    return await make_task_out(db, task)


@router.get("/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user)
    return await make_task_out(db, task, include_context=True)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: int, payload: TaskUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    actor_role = await require_task_access(db, task, user, edit=True)
    data = payload.model_dump(exclude_unset=True)
    if "section_id" in data and data["section_id"] is not None:
        section = await db.get(Section, data["section_id"])
        if section is None or section.workspace_id != task.workspace_id:
            raise HTTPException(400, "Target section must belong to the same workspace")
        if data["section_id"] != task.section_id and actor_role not in {"owner", "moderator", "participant"}:
            raise HTTPException(403, "Only workspace owners, moderators or participants can move a task between sections")
    for field in ("curator_id", "assignee_id"):
        if field in data and data[field] is not None:
            await ensure_workspace_user(db, task.workspace_id, data[field])
    tag_ids = data.pop("tag_ids", None)
    for key, value in data.items():
        setattr(task, key, value)
    if tag_ids is not None:
        await validate_tags(db, task.workspace_id, tag_ids, user.id)
        await replace_task_tags(db, task.id, tag_ids)
    sub_result = await db.execute(select(Subtask.estimated_minutes).where(Subtask.task_id == task.id))
    subtask_total = sum(sub_result.scalars().all())
    if subtask_total > task.estimated_minutes:
        task.estimated_minutes = subtask_total
    task.system_priority = calculate_system_priority(task)
    await db.commit()
    await db.refresh(task)
    return await make_task_out(db, task)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    role = await require_workspace_member(db, task.workspace_id, user.id)
    section_result = await db.execute(select(SectionMember.role).where(
        SectionMember.section_id == task.section_id, SectionMember.user_id == user.id
    ))
    section_role = section_result.scalar_one_or_none()
    elevated = role in {"owner", "moderator", "participant"} or section_role == "participant"
    if not elevated and task.created_by != user.id:
        raise HTTPException(403, "Ordinary users can delete only tasks they created")
    await db.delete(task)
    await db.commit()


@router.post("/tasks/{task_id}/complete", response_model=TaskOut)
async def complete_task(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    role = await require_task_access(db, task, user, edit=False)
    if task.curator_id is not None and task.curator_id != user.id and role not in {"owner", "moderator"}:
        raise HTTPException(403, "Only the curator, workspace owner or moderator can complete this task")
    try:
        await TaskService(db).complete_task(task, user)
    except TaskRuleError as error:
        raise HTTPException(409, str(error)) from error
    return await make_task_out(db, task)


@router.post("/tasks/{task_id}/reopen", response_model=TaskOut)
async def reopen_task(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user, edit=True)
    task.completed = False
    task.completed_at = None
    await db.commit()
    await db.refresh(task)
    return await make_task_out(db, task)


@router.get("/tasks/{task_id}/subtasks", response_model=list[SubtaskOut])
async def list_subtasks(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user)
    return await TaskRepository(db).list_subtasks(task_id)


@router.post("/tasks/{task_id}/subtasks", response_model=SubtaskOut, status_code=201)
async def create_subtask(task_id: int, payload: SubtaskCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user, edit=True)
    if task.completed:
        raise HTTPException(409, "Reopen the task before adding a subtask")
    current_subtasks = await TaskRepository(db).list_subtasks(task_id)
    positions = [item.position for item in current_subtasks]
    subtask = Subtask(task_id=task_id, position=max(positions, default=-1) + 1, **payload.model_dump())
    db.add(subtask)
    await db.flush()
    estimates = await TaskRepository(db).get_subtask_estimates(task_id)
    task.estimated_minutes = max(task.estimated_minutes, sum(estimates))
    task.system_priority = calculate_system_priority(task)
    await db.commit()
    await db.refresh(subtask)
    return subtask


@router.patch("/subtasks/{subtask_id}", response_model=SubtaskOut)
async def update_subtask(subtask_id: int, payload: SubtaskUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    subtask = await TaskRepository(db).get_subtask(subtask_id)
    if subtask is None:
        raise HTTPException(404, "Subtask not found")
    task = await TaskRepository(db).get_task(subtask.task_id)
    await require_task_access(db, task, user, edit=True)
    data = payload.model_dump(exclude_unset=True)
    try:
        return await TaskService(db).update_subtask(
            subtask=subtask, task=task, user=user, data=data
        )
    except TaskRuleError as error:
        raise HTTPException(409, str(error)) from error


@router.delete("/subtasks/{subtask_id}", status_code=204)
async def delete_subtask(subtask_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    subtask = await TaskRepository(db).get_subtask(subtask_id)
    if subtask is None:
        raise HTTPException(404, "Subtask not found")
    task = await TaskRepository(db).get_task(subtask.task_id)
    await require_task_access(db, task, user, edit=True)
    if task.completed:
        raise HTTPException(409, "Reopen the task before deleting its subtasks")
    await db.delete(subtask)
    await db.commit()


@router.get("/workspaces/{workspace_id}/tags", response_model=list[TagOut])
async def list_tags(workspace_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await require_workspace_member(db, workspace_id, user.id)
    result = await db.execute(select(Tag).where(Tag.workspace_id == workspace_id).order_by(Tag.name))
    return result.scalars().all()


@router.post("/workspaces/{workspace_id}/tags", response_model=TagOut, status_code=201)
async def create_tag(workspace_id: int, payload: TagCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await require_workspace_member(db, workspace_id, user.id)
    tag = Tag(workspace_id=workspace_id, created_by=user.id, **payload.model_dump())
    db.add(tag)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(409, "A tag with this name already exists in the workspace")
    await db.refresh(tag)
    return tag


@router.delete("/tags/{tag_id}", status_code=204)
async def delete_tag(tag_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    tag = await db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(404, "Tag not found")
    role = await require_workspace_member(db, tag.workspace_id, user.id)
    if tag.created_by != user.id and role not in {"owner", "moderator"}:
        raise HTTPException(403, "Only the tag creator, workspace owner or moderator can delete this tag")
    await db.delete(tag)
    await db.commit()


@router.get("/tasks/{task_id}/dependencies")
async def list_dependencies(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user)
    depends_on = await db.execute(select(Task).join(TaskDependency, TaskDependency.depends_on_task_id == Task.id).where(TaskDependency.task_id == task_id))
    depended_by = await db.execute(select(Task).join(TaskDependency, TaskDependency.task_id == Task.id).where(TaskDependency.depends_on_task_id == task_id))

    async def visible_tasks(items):
        visible = []
        for item in items:
            try:
                await require_task_access(db, item, user)
            except HTTPException as error:
                if error.status_code != 403:
                    raise
                continue
            visible.append({"id": item.id, "title": item.title, "completed": item.completed})
        return visible

    return {
        "depends_on": await visible_tasks(depends_on.scalars().all()),
        "depended_by": await visible_tasks(depended_by.scalars().all()),
    }


@router.post("/tasks/{task_id}/dependencies/{depends_on_id}", status_code=201)
async def add_dependency(task_id: int, depends_on_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task, other = await TaskRepository(db).get_task(task_id), await TaskRepository(db).get_task(depends_on_id)
    if task is None or other is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user, edit=True)
    await require_task_access(db, other, user)
    if task.id == other.id or task.workspace_id != other.workspace_id:
        raise HTTPException(400, "A dependency must reference a different task in the same workspace")
    # Prevent a cycle: if other already depends (directly or indirectly) on task, reject.
    graph = await db.execute(select(TaskDependency.task_id, TaskDependency.depends_on_task_id).join(Task, Task.id == TaskDependency.task_id).where(Task.workspace_id == task.workspace_id))
    edges = graph.all()
    adjacency: dict[int, list[int]] = {}
    for source, target in edges:
        adjacency.setdefault(source, []).append(target)
    stack, visited = [depends_on_id], set()
    while stack:
        node = stack.pop()
        if node == task_id:
            raise HTTPException(409, "This dependency would create a cycle")
        if node not in visited:
            visited.add(node)
            stack.extend(adjacency.get(node, []))
    existing = await db.execute(select(TaskDependency).where(TaskDependency.task_id == task_id, TaskDependency.depends_on_task_id == depends_on_id))
    if existing.scalar_one_or_none() is None:
        db.add(TaskDependency(task_id=task_id, depends_on_task_id=depends_on_id))
        await db.commit()
    return {"message": "Dependency added"}


@router.delete("/tasks/{task_id}/dependencies/{depends_on_id}", status_code=204)
async def remove_dependency(task_id: int, depends_on_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user, edit=True)
    await db.execute(delete(TaskDependency).where(TaskDependency.task_id == task_id, TaskDependency.depends_on_task_id == depends_on_id))
    await db.commit()


@router.get("/tasks/{task_id}/time-entries", response_model=list[TimeEntryOut])
async def task_time_entries(task_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    task = await TaskRepository(db).get_task(task_id)
    if task is None:
        raise HTTPException(404, "Task not found")
    await require_task_access(db, task, user)
    return await TaskRepository(db).list_task_time_entries(task_id)
