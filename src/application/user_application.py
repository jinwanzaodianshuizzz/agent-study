from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import User
from schemas import UserCreate
from services.user_service import create_user

async def register_user(
    db: AsyncSession,
    user_data: UserCreate,
):
    async with db.begin():
        result = await db.execute(
            select(User).where(
                User.username == user_data.username
            )
        )

        existing_user = result.scalar_one_or_none()

        if existing_user:
            raise ValueError("用户名已存在")

        user = await create_user(db, user_data)

        return user