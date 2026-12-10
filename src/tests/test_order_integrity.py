
import asyncio
from types import SimpleNamespace
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import SessionFactory
from models import Order, Stock
from application import order_application


async def main():
    # 1. 获取一条已有订单，准备制造 order_no 唯一约束冲突
    async with SessionFactory() as db:
        existing_order = await db.scalar(
            select(Order).limit(1)
        )

        if existing_order is None:
            raise RuntimeError("数据库中没有已有订单，无法执行测试")

        existing_order_no = existing_order.order_no

        # 2. 找一条可购买且库存大于 0 的商品
        stock = await db.scalar(
            select(Stock)
            .where(
                Stock.status == "ACTIVE",
                Stock.quantity >= 1,
            )
            .limit(1)
        )

        if stock is None:
            raise RuntimeError("没有可用于测试的商品")

        stock_id = stock.id
        before_quantity = stock.quantity

        request_id = "REQ_INTEGRITY_ROLLBACK_TEST"

        # 确保本次 request_id 没有被使用
        existing_request = await db.scalar(
            select(Order).where(
                Order.request_id == request_id
            )
        )

        if existing_request is not None:
            raise RuntimeError("测试 request_id 已存在，请更换")

    # 3. 保存原始 uuid4，并临时制造重复 order_no
    original_uuid4 = order_application.uuid4

    order_application.uuid4 = lambda: SimpleNamespace(
        hex=existing_order_no.removeprefix("ORD")
    )

    try:
        # 4. 执行订单创建，预期 INSERT 发生唯一约束冲突
        async with SessionFactory() as db:
            await order_application.create_order(
                db=db,
                request_id=request_id,
                user_id=1001,
                stock_id=stock_id,
                quantity=1,
                unit_price=Decimal("99.00"),
            )

        raise AssertionError("预期发生 IntegrityError，但订单创建成功")

    except IntegrityError:
        print("订单 INSERT：IntegrityError，符合预期")

    finally:
        # 5. 恢复原始 uuid4，避免影响其他代码
        order_application.uuid4 = original_uuid4

    # 6. 使用新 Session 验证事务回滚结果
    async with SessionFactory() as db:
        stock = await db.get(Stock, stock_id)

        failed_order = await db.scalar(
            select(Order).where(
                Order.request_id == request_id
            )
        )

        print(f"扣减前库存：{before_quantity}")
        print(f"测试后库存：{stock.quantity}")
        print(f"失败订单是否存在：{failed_order is not None}")

        assert stock.quantity == before_quantity
        assert failed_order is None

        print("测试通过：订单 INSERT 失败后，库存已回滚")


if __name__ == "__main__":
    asyncio.run(main())
