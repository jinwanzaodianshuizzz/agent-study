from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Order


async def create_order_record(
        db: AsyncSession,
        order_no: str,
        request_id: str,
        user_id: int,
        stock_id: int,
        quantity: int,
        unit_price,
) -> Order:
    total_amount = unit_price * quantity

    order = Order(
        order_no=order_no,
        request_id=request_id,
        user_id=user_id,
        stock_id=stock_id,
        quantity=quantity,
        unit_price=unit_price,
        total_amount=total_amount,
        status="PENDING",
    )

    db.add(order)

    # 将 INSERT 发送到数据库，但不提交事务
    await db.flush()

    return order

async def get_order_by_request_id(
    db: AsyncSession,
    request_id: str,
) -> Order | None:
    result = await db.execute(
        select(Order).where(
            Order.request_id == request_id
        )
    )

    return result.scalar_one_or_none()