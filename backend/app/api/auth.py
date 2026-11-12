from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.models import User, Workspace, WorkspaceMember, Section
from app.repositories.users import UserRepository
from app.schemas.schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenOut, status_code=201)
async def register(payload: RegisterIn, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower()

    users = UserRepository(db)

    if await users.get_by_email(email):
        raise HTTPException(409, "An account with this email already exists")
    
    timezone_name = payload.timezone or settings.default_timezone
    try:
        ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        timezone_name = settings.default_timezone
        
    user = User(email=email, display_name=payload.display_name.strip(), password_hash=hash_password(payload.password), timezone=timezone_name)
    db.add(user)
    await db.flush()

    life = Workspace(name="Life", icon="leaf", color="#36a37b", owner_id=user.id, is_default=True)
    db.add(life)
    await db.flush()

    db.add(WorkspaceMember(workspace_id=life.id, user_id=user.id, role="owner"))
    db.add(Section(workspace_id=life.id, name="Личное", icon="heart", color="#36a37b", position=0, created_by=user.id))
    await db.commit()
    
    await db.refresh(user)
    return TokenOut(access_token=create_access_token(str(user.id)), user=user)


@router.post("/login", response_model=TokenOut)
async def login(payload: LoginIn, db: AsyncSession = Depends(get_db)):
    user = await UserRepository(db).get_by_email(payload.email.lower())
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return TokenOut(access_token=create_access_token(str(user.id)), user=user)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user
