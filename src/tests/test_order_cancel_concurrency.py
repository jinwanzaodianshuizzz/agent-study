import asyncio
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select

from database import SessionFactory
from models import Order, Stock
from application.order_application import (
    create_order,
    cancel_order,
)


async def main():
    request_id = f"REQ_CANCEL_{uuid4().hex.upper()}"

    # 1. 创建一笔新的待支付订单
    async with SessionFactory() as db:
        order = await create_order(
            db=db,
            request_id=request_id,
            user_id=1001,
            stock_id=1,
            quantity=2,
            unit_price=Decimal("99.00"),
        )

        order_id = order.id

    # 2. 记录订单创建后的库存
    async with SessionFactory() as db:
        stock = await db.get(Stock, 1)
        stock_before_cancel = stock.quantity

    # 3. 定义并发取消任务
    async def cancel_task():
        async with SessionFactory() as db:
            return await cancel_order(
                db=db,
                order_id=order_id,
            )

    # 4. 同时发起 10 个取消请求
    results = await asyncio.gather(
        *[cancel_task() for _ in range(10)],
        return_exceptions=True,
    )

    success_count = sum(
        not isinstance(result, Exception)
        for result in results
    )

    failure_count = len(results) - success_count

    # 5. 查询最终订单和库存
    async with SessionFactory() as db:
        order = await db.get(Order, order_id)
        stock = await db.get(Stock, 1)

        print(f"订单 ID：{order.id}")
        print(f"订单状态：{order.status}")
        print(f"取消成功次数：{success_count}")
        print(f"取消失败次数：{failure_count}")
        print(f"取消前库存：{stock_before_cancel}")
        print(f"取消后库存：{stock.quantity}")

        for index, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"请求 {index + 1} 失败：{result!r}")


if __name__ == "__main__":
    asyncio.run(main())