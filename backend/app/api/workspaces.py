import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, require_workspace_member, require_workspace_manager, workspace_role, ensure_workspace_user
from app.db.session import get_db
from app.models.models import User, Workspace, WorkspaceMember, WorkspaceInvite, Section, SectionMember
from app.schemas.schemas import WorkspaceCreate, WorkspaceUpdate, WorkspaceOut, SectionCreate, SectionUpdate, SectionOut, InviteOut, JoinIn, WorkspaceMemberRoleUpdate, SectionMemberRoleUpdate

router = APIRouter(tags=["workspaces"])


@router.get("/workspaces", response_model=list[WorkspaceOut])
async def list_workspaces(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(Workspace).outerjoin(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id).where(
        (Workspace.owner_id == user.id) | (WorkspaceMember.user_id == user.id)
    ).order_by(Workspace.is_default.desc(), Workspace.name)
    result = await db.execute(stmt)
    workspaces = result.scalars().unique().all()
    output = []
    for item in workspaces:
        output.append(WorkspaceOut.model_validate(item).model_copy(update={"my_role": await workspace_role(db, item.id, user.id)}))
    return output


@router.post("/workspaces", response_model=WorkspaceOut, status_code=201)
async def create_workspace(payload: WorkspaceCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    workspace = Workspace(**payload.model_dump(), owner_id=user.id, is_default=False)
    db.add(workspace)
    await db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner"))
    await db.commit()
    await db.refresh(workspace)
    return WorkspaceOut.model_validate(workspace).model_copy(update={"my_role": "owner"})


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceOut)
async def update_workspace(workspace_id: int, payload: WorkspaceUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    if workspace.owner_id != user.id:
        raise HTTPException(403, "Only the workspace owner can edit workspace settings")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(workspace, key, value)
    await db.commit()
    await db.refresh(workspace)
    return WorkspaceOut.model_validate(workspace).model_copy(update={"my_role": await workspace_role(db, workspace_id, user.id)})


@router.delete("/workspaces/{workspace_id}", status_code=204)
async def delete_workspace(workspace_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    if workspace.is_default:
        raise HTTPException(400, "The default Life workspace cannot be deleted")
    if workspace.owner_id != user.id:
        raise HTTPException(403, "Only the workspace owner can delete it")
    await db.delete(workspace)
    await db.commit()


@router.get("/workspaces/{workspace_id}/members")
async def list_members(workspace_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await require_workspace_member(db, workspace_id, user.id)
    result = await db.execute(select(User, WorkspaceMember.role).join(WorkspaceMember, WorkspaceMember.user_id == User.id).where(WorkspaceMember.workspace_id == workspace_id).order_by(User.display_name))
    return [{"id": member.id, "display_name": member.display_name, "email": member.email, "role": role} for member, role in result.all()]


@router.patch("/workspaces/{workspace_id}/members/{member_user_id}")
async def update_member_role(workspace_id: int, member_user_id: int, payload: WorkspaceMemberRoleUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    actor_role = await require_workspace_manager(db, workspace_id, user.id)
    workspace = await db.get(Workspace, workspace_id)
    if member_user_id == workspace.owner_id:
        raise HTTPException(400, "The workspace owner's role cannot be changed")
    if actor_role != "owner" and payload.role == "moderator":
        raise HTTPException(403, "Only the owner can appoint moderators")
    result = await db.execute(select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == member_user_id
    ))
    member = result.scalar_one_or_none()
    if member is None:
        raise HTTPException(404, "Workspace member not found")
    if actor_role != "owner" and member.role == "moderator":
        raise HTTPException(403, "Only the owner can change a moderator's role")
    member.role = payload.role
    await db.commit()
    return {"user_id": member_user_id, "role": member.role}


@router.delete("/workspaces/{workspace_id}/members/{member_user_id}", status_code=204)
async def remove_member(workspace_id: int, member_user_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    actor_role = await require_workspace_manager(db, workspace_id, user.id)
    workspace = await db.get(Workspace, workspace_id)
    if member_user_id == workspace.owner_id:
        raise HTTPException(400, "The workspace owner cannot be removed")
    result = await db.execute(select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == member_user_id
    ))
    member = result.scalar_one_or_none()
    if member is None:
        raise HTTPException(404, "Workspace member not found")
    if actor_role != "owner" and member.role not in {"participant", "user"}:
        raise HTTPException(403, "Moderators can remove only participants and users")
    # Remove section-level grants too; otherwise a stale SectionMember row could
    # accidentally restore access if the person later rejoins via an invite.
    section_ids = select(Section.id).where(Section.workspace_id == workspace_id)
    await db.execute(delete(SectionMember).where(
        SectionMember.user_id == member_user_id,
        SectionMember.section_id.in_(section_ids),
    ))
    await db.delete(member)
    await db.commit()


@router.post("/workspaces/{workspace_id}/invites", response_model=InviteOut, status_code=201)
async def create_invite(workspace_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    if workspace.owner_id != user.id:
        raise HTTPException(403, "Only the workspace owner can create invitations")
    code = secrets.token_urlsafe(12)
    invite = WorkspaceInvite(workspace_id=workspace_id, code=code, created_by=user.id)
    db.add(invite)
    await db.commit()
    return InviteOut(code=code, invite_url=f"/join/{code}", uses=0)


@router.post("/workspaces/join", response_model=WorkspaceOut)
async def join_workspace(payload: JoinIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(select(WorkspaceInvite).where(WorkspaceInvite.code == payload.code))
    invite = result.scalar_one_or_none()
    if invite is None:
        raise HTTPException(404, "Invitation code not found")
    existing = await db.execute(select(WorkspaceMember).where(WorkspaceMember.workspace_id == invite.workspace_id, WorkspaceMember.user_id == user.id))
    if existing.scalar_one_or_none() is None:
        db.add(WorkspaceMember(workspace_id=invite.workspace_id, user_id=user.id, role="user"))
    invite.uses += 1
    await db.commit()
    workspace = await db.get(Workspace, invite.workspace_id)
    return WorkspaceOut.model_validate(workspace).model_copy(update={"my_role": await workspace_role(db, workspace.id, user.id)})


@router.get("/workspaces/{workspace_id}/sections", response_model=list[SectionOut])
async def list_sections(workspace_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await require_workspace_member(db, workspace_id, user.id)
    result = await db.execute(select(Section).where(Section.workspace_id == workspace_id).order_by(Section.position, Section.id))
    return result.scalars().all()


@router.post("/workspaces/{workspace_id}/sections", response_model=SectionOut, status_code=201)
async def create_section(workspace_id: int, payload: SectionCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await require_workspace_manager(db, workspace_id, user.id)
    section = Section(workspace_id=workspace_id, created_by=user.id, **payload.model_dump())
    db.add(section)
    await db.commit()
    await db.refresh(section)
    return section


@router.patch("/sections/{section_id}", response_model=SectionOut)
async def update_section(section_id: int, payload: SectionUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    section = await db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    await require_workspace_manager(db, section.workspace_id, user.id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(section, key, value)
    await db.commit()
    await db.refresh(section)
    return section


@router.get("/sections/{section_id}/members")
async def list_section_members(section_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    section = await db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    await require_workspace_member(db, section.workspace_id, user.id)
    result = await db.execute(select(User, SectionMember.role).join(SectionMember, SectionMember.user_id == User.id).where(SectionMember.section_id == section_id).order_by(User.display_name))
    return [{"id": member.id, "display_name": member.display_name, "email": member.email, "role": role} for member, role in result.all()]


@router.put("/sections/{section_id}/members/{member_user_id}")
async def set_section_member_role(section_id: int, member_user_id: int, payload: SectionMemberRoleUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    section = await db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    await require_workspace_manager(db, section.workspace_id, user.id)
    await ensure_workspace_user(db, section.workspace_id, member_user_id)
    result = await db.execute(select(SectionMember).where(SectionMember.section_id == section_id, SectionMember.user_id == member_user_id))
    member = result.scalar_one_or_none()
    if member is None:
        member = SectionMember(section_id=section_id, user_id=member_user_id, role=payload.role)
        db.add(member)
    else:
        member.role = payload.role
    await db.commit()
    return {"user_id": member_user_id, "role": member.role}


@router.delete("/sections/{section_id}/members/{member_user_id}", status_code=204)
async def remove_section_member(section_id: int, member_user_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    section = await db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    await require_workspace_manager(db, section.workspace_id, user.id)
    result = await db.execute(select(SectionMember).where(SectionMember.section_id == section_id, SectionMember.user_id == member_user_id))
    member = result.scalar_one_or_none()
    if member:
        await db.delete(member)
        await db.commit()


@router.delete("/sections/{section_id}", status_code=204)
async def delete_section(section_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    section = await db.get(Section, section_id)
    if section is None:
        raise HTTPException(404, "Section not found")
    await require_workspace_manager(db, section.workspace_id, user.id)
    await db.delete(section)
    await db.commit()
