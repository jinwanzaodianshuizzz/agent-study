from sqlalchemy.ext.asyncio import AsyncSession

from schemas import UserCreate

from models import User


async def create_user(
        db: AsyncSession,
        user_data: UserCreate,
) -> User:
    user = User(
        username=user_data.username,
        age=user_data.age,
        email=user_data.email,
    )

    db.add(user)
    await db.flush()
    await db.refresh(user)

    return user
