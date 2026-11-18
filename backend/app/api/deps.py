import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.models import User, Workspace, WorkspaceMember, Task, SectionMember
from app.repositories.users import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User:
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials", headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = int(decode_access_token(token))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized
    user = await UserRepository(db).get_by_id(user_id)
    if user is None:
        raise unauthorized
    return user

async def get_user(id: int, db: AsyncSession = Depends(get_db)) -> User:
    user = await UserRepository(db).get_by_id(id)

    return user


async def workspace_role(db: AsyncSession, workspace_id: int, user_id: int) -> str | None:
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        return None
    if workspace.owner_id == user_id:
        return "owner"
    result = await db.execute(select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id
    ))
    member = result.scalar_one_or_none()
    return member.role if member else None


async def require_workspace_member(db: AsyncSession, workspace_id: int, user_id: int) -> str:
    role = await workspace_role(db, workspace_id, user_id)
    if role is None:
        raise HTTPException(403, "You are not a member of this workspace")
    return role


async def require_workspace_manager(db: AsyncSession, workspace_id: int, user_id: int) -> str:
    role = await require_workspace_member(db, workspace_id, user_id)
    if role not in {"owner", "moderator"}:
        raise HTTPException(403, "Only the owner or a moderator can perform this action")
    return role


async def require_task_access(db: AsyncSession, task: Task, user: User, edit: bool = False) -> str:
    role = await workspace_role(db, task.workspace_id, user.id)
    # A curator or assignee retains access even when their workspace/section role is "user".
    assigned = user.id in {task.curator_id, task.assignee_id}
    created = task.created_by == user.id
    section_result = await db.execute(select(SectionMember.role).where(
        SectionMember.section_id == task.section_id, SectionMember.user_id == user.id
    ))
    section_role = section_result.scalar_one_or_none()
    elevated = role in {"owner", "moderator", "participant"} or section_role == "participant"
    if role is None or (not elevated and not assigned and not created):
        raise HTTPException(403, "You do not have access to this task")
    if edit and not elevated and not assigned:
        raise HTTPException(403, "You can edit only tasks assigned to you")
    return role


async def ensure_workspace_user(db: AsyncSession, workspace_id: int, user_id: int) -> None:
    if await workspace_role(db, workspace_id, user_id) is None:
        raise HTTPException(400, "Selected curator/assignee must be a workspace member")
