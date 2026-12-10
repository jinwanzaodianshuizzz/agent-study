from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from services.order_service import (
    create_order_record,
    get_order_by_request_id, get_order_by_id, update_order_status, pay_order,
)
from services.stock_service import deduct_stock, restore_stock


async def create_order(
        db: AsyncSession,
        request_id: str,
        user_id: int,
        stock_id: int,
        quantity: int,
        unit_price: Decimal,
):
    async with db.begin():
        # 根据 request_id 获取事务级 Advisory Lock
        await db.execute(
            text("""
                SELECT pg_advisory_xact_lock(
                    hashtextextended(:request_id, 0)
                )
            """),
            {"request_id": request_id},
        )
        # 1. 查询是否已经创建过订单
        existing_order = await get_order_by_request_id(
            db=db,
            request_id=request_id,
        )

        if existing_order is not None:
            return existing_order

        # 2. 扣减库存
        success = await deduct_stock(
            db=db,
            stock_id=stock_id,
            quantity=quantity,
        )

        if not success:
            raise ValueError("库存不足或商品不可购买")

        # 3. 创建订单
        order_no = f"ORD{uuid4().hex.upper()}"

        order = await create_order_record(
            db=db,
            order_no=order_no,
            request_id=request_id,
            user_id=user_id,
            stock_id=stock_id,
            quantity=quantity,
            unit_price=unit_price,
        )

        return order

async def cancel_order(
    db: AsyncSession,
    order_id: int,
):
    async with db.begin():
        order = await get_order_by_id(
            db=db,
            order_id=order_id,
        )

        if order is None:
            raise ValueError("订单不存在")

        success = await update_order_status(
            db=db,
            order_id=order_id,
            current_status="PENDING",
            target_status="CANCELLED",
        )

        if not success:
            raise ValueError("当前订单状态不允许取消")

        # 恢复订单购买的库存
        restored = await restore_stock(
            db=db,
            stock_id=order.stock_id,
            quantity=order.quantity,
        )

        if not restored:
            raise ValueError("库存恢复失败")

        return order

async def pay_order_application(
    db: AsyncSession,
    order_id: int,
):
    async with db.begin():
        success = await pay_order(
            db=db,
            order_id=order_id,
        )

        if not success:
            raise ValueError(
                "订单不存在或当前订单状态不允许支付"
            )

        return {
            "order_id": order_id,
            "status": "PAID",
        }