from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from services.order_service import (
    create_order_record,
    get_order_by_request_id,
)
from services.stock_service import deduct_stock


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
