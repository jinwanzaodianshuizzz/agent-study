import asyncio
from decimal import Decimal
from uuid import uuid4

from database import SessionFactory
from models import Order, Stock
from application.order_application import (
    create_order,
    cancel_order,
    pay_order_application,
)


async def main():
    request_id = f"REQ_PAY_CANCEL_{uuid4().hex.upper()}"

    # 1. 创建一笔待支付订单
    async with SessionFactory() as db:
        order = await create_order(
            db=db,
            request_id=request_id,
            user_id=1001,
            stock_id=1,
            quantity=1,
            unit_price=Decimal("99.00"),
        )

        order_id = order.id

    # 2. 记录订单创建后的库存
    async with SessionFactory() as db:
        stock = await db.get(Stock, 1)
        stock_before_race = stock.quantity

    # 3. 使用 Event 尽可能让两个请求同时开始
    start_event = asyncio.Event()

    async def cancel_task():
        await start_event.wait()

        async with SessionFactory() as db:
            return await cancel_order(
                db=db,
                order_id=order_id,
            )

    async def pay_task():
        await start_event.wait()

        async with SessionFactory() as db:
            return await pay_order_application(
                db=db,
                order_id=order_id,
            )

    # 4. 并发执行支付和取消
    cancel_future = asyncio.create_task(cancel_task())
    pay_future = asyncio.create_task(pay_task())

    start_event.set()

    pay_result, cancel_result = await asyncio.gather(
        pay_future,
        cancel_future,
        return_exceptions=True,
    )

    # 5. 统计结果
    cancel_success = not isinstance(
        cancel_result, Exception
    )
    pay_success = not isinstance(
        pay_result, Exception
    )

    # 6. 查询最终订单状态和库存
    async with SessionFactory() as db:
        order = await db.get(Order, order_id)
        stock = await db.get(Stock, 1)

        print("========== 并发竞争结果 ==========")
        print(f"订单 ID：{order_id}")
        print(f"取消是否成功：{cancel_success}")
        print(f"支付是否成功：{pay_success}")
        print(f"最终订单状态：{order.status}")
        print(f"竞争前库存：{stock_before_race}")
        print(f"竞争后库存：{stock.quantity}")

        if isinstance(cancel_result, Exception):
            print(f"取消异常：{cancel_result!r}")

        if isinstance(pay_result, Exception):
            print(f"支付异常：{pay_result!r}")

        # 7. 验证业务约束
        assert cancel_success != pay_success, (
            "异常：支付和取消不能同时成功，也不能同时失败"
        )

        if order.status == "CANCELLED":
            assert cancel_success
            assert not pay_success
            assert stock.quantity == stock_before_race + 1

        elif order.status == "PAID":
            assert pay_success
            assert not cancel_success
            assert stock.quantity == stock_before_race

        else:
            raise AssertionError(
                f"订单最终状态异常：{order.status}"
            )

        print("========== 测试通过 ==========")


if __name__ == "__main__":
    asyncio.run(main())