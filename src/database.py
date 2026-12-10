from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

DATABASE_URL = (
    "postgresql+psycopg://postgres:postgres@localhost:5432/fastapi_demo"
)

engine = create_async_engine(
    DATABASE_URL,
    echo=True,
)

SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionFactory() as session:
        print(f"创建 Session: {id(session)}")

        try:
            yield session
        finally:
            print(f"准备清理 Session: {id(session)}")

    print("Session 已退出 async with")