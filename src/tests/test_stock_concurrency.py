import asyncio
import time

from sqlalchemy import select

from database import SessionFactory
from models import Stock
from application.stock_application import purchase_stock_pessimistic


async def main():
    start_time = time.perf_counter()
    a_locked = asyncio.Event()

    async def task_a():
        async with SessionFactory() as db:
            async with db.begin():
                result = await db.execute(
                    select(Stock)
                    .where(Stock.id == 1)
                    .with_for_update()
                )
                result.scalar_one()
                print("A：锁定商品 1")
                a_locked.set()

                await asyncio.sleep(3)

        print("A：释放锁")

    async def task_b():
        await a_locked.wait()

        start = time.perf_counter()

        async with SessionFactory() as db:
            async with db.begin():
                result = await db.execute(
                    select(Stock)
                    .where(Stock.id == 2)
                    .with_for_update()
                )
                result.scalar_one()
                print("B：获取商品 2 的锁")

        print(f"B：耗时 {time.perf_counter() - start:.2f} 秒")

    await asyncio.gather(task_a(), task_b())


if __name__ == "__main__":
    asyncio.run(main())
