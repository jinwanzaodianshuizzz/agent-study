
import asyncio
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text

from database import SessionFactory
from models import Order, Stock
from application.order_application import create_order, cancel_order
from services.order_service import pay_order


async def wait_until_cancel_is_blocked(
    db,
    timeout: float = 5.0,
):
    """等待 PostgreSQL 确认取消 UPDATE 正在等待行锁。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout

    while loop.time() < deadline:
        result = await db.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_stat_activity
                    WHERE wait_event_type = 'Lock'
                      AND state = 'active'
                      AND query ILIKE '%UPDATE orders%'
                      AND pid <> pg_backend_pid()
                )
            """)
        )

        if result.scalar_one():
            print("已确认：取消事务正在等待订单行锁")
            return

        await asyncio.sleep(0.05)

    raise TimeoutError("未检测到取消事务等待订单行锁")


async def main():
    request_id = f"REQ_PAY_FIRST_{uuid4().hex.upper()}"

    # 1. 创建订单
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

    # 2. 记录下单后的库存
    async with SessionFactory() as db:
        stock = await db.get(Stock, 1)
        stock_before_race = stock.quantity

    async def cancel_task():
        async with SessionFactory() as db:
            return await cancel_order(db=db, order_id=order_id)

    cancel_future = None

    # 3. 支付事务先更新状态，但暂不提交
    async with SessionFactory() as pay_db:
        async with pay_db.begin():
            pay_success = await pay_order(
                db=pay_db,
                order_id=order_id,
            )
            assert pay_success, "支付状态更新失败"

            print("支付事务已将订单更新为 PAID，但尚未提交")

            # 4. 启动取消事务
            cancel_future = asyncio.create_task(cancel_task())

            # 5. 确认取消事务真的被行锁阻塞
            async with SessionFactory() as monitor_db:
                await wait_until_cancel_is_blocked(monitor_db)

            print("准备提交支付事务")

        # 6. 离开 begin，支付事务提交并释放行锁

    # 7. 取消事务获得执行机会，重新检查状态
    cancel_result = await asyncio.gather(
        cancel_future,
        return_exceptions=True,
    )

    cancel_result = cancel_result[0]
    cancel_success = not isinstance(cancel_result, Exception)

    # 8. 查询最终状态和库存
    async with SessionFactory() as db:
        order = await db.get(Order, order_id)
        stock = await db.get(Stock, 1)

        print("========== 并发竞争结果 ==========")
        print(f"订单 ID：{order_id}")
        print(f"支付是否成功：{pay_success}")
        print(f"取消是否成功：{cancel_success}")
        print(f"最终订单状态：{order.status}")
        print(f"竞争前库存：{stock_before_race}")
        print(f"竞争后库存：{stock.quantity}")

        if isinstance(cancel_result, Exception):
            print(f"取消异常：{cancel_result!r}")

        assert pay_success
        assert not cancel_success
        assert isinstance(cancel_result, ValueError)
        assert order.status == "PAID"
        assert stock.quantity == stock_before_race

        print("========== 测试通过 ==========")


if __name__ == "__main__":
    asyncio.run(main())
