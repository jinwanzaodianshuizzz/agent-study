import asyncio

from sqlalchemy import select

from database import SessionFactory
from models import Stock
from application.stock_application import (
    purchase_stock,
    purchase_stock_optimistic,
    purchase_stock_pessimistic, purchase_stock_optimistic_with_retry,
)


async def purchase_once(strategy: str):
    async with SessionFactory() as db:
        try:
            if strategy == "atomic":
                return await purchase_stock(db, 1, 1)

            elif strategy == "pessimistic":
                return await purchase_stock_pessimistic(db, 1, 1)

            elif strategy == "optimistic":
                return await purchase_stock_optimistic_with_retry(
                    db,
                    stock_id=1,
                    quantity=1,
                    max_retries=20,
                )
            else:
                raise ValueError("未知策略")

        except ValueError:
            return False


async def run_test(strategy: str):
    # 并发执行 20 次购买
    results = await asyncio.gather(
        *[purchase_once(strategy) for _ in range(20)]
    )

    success_count = sum(results)
    fail_count = len(results) - success_count

    async with SessionFactory() as db:
        result = await db.execute(
            select(Stock).where(Stock.id == 1)
        )
        stock = result.scalar_one()

        print(f"\n策略：{strategy}")
        print(f"购买成功：{success_count}")
        print(f"购买失败：{fail_count}")
        print(f"最终库存：{stock.quantity}")
        print(f"最终版本号：{stock.version}")


if __name__ == "__main__":
    asyncio.run(run_test("optimistic"))
