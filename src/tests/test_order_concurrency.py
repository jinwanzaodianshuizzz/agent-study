import asyncio
from decimal import Decimal

from database import SessionFactory
from application.order_application import create_order


async def submit_order(request_id: str):
    async with SessionFactory() as db:
        return await create_order(
            db=db,
            request_id=request_id,
            user_id=1001,
            stock_id=1,
            quantity=2,
            unit_price=Decimal("99.00"),
        )


async def main():
    results = await asyncio.gather(
        *[
            submit_order("REQ_CONCURRENT_001")
            for _ in range(10)
        ],
        return_exceptions=True,
    )

    success_count = sum(
        not isinstance(result, Exception)
        for result in results
    )

    print(f"请求总数：{len(results)}")
    print(f"成功请求：{success_count}")

    order_numbers = {
        result.order_no
        for result in results
        if not isinstance(result, Exception)
    }

    print(f"不同订单号数量：{len(order_numbers)}")

    for index, result in enumerate(results):
        if isinstance(result, Exception):
            print(f"请求 {index + 1} 异常：{result!r}")

    async with SessionFactory() as db:
        from sqlalchemy import select
        from models import Stock, Order

        stock = await db.get(Stock, 1)

        orders = await db.execute(
            select(Order).where(
                Order.request_id == "REQ_CONCURRENT_001"
            )
        )

        order_list = orders.scalars().all()

        print(f"最终库存：{stock.quantity}")
        print(f"订单记录数：{len(order_list)}")


if __name__ == "__main__":
    asyncio.run(main())
