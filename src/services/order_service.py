from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models import Order
from services.stock_service import restore_stock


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


async def get_order_by_id(
        db: AsyncSession,
        order_id: int,
) -> Order | None:
    result = await db.execute(
        select(Order).where(
            Order.id == order_id
        )
    )

    return result.scalar_one_or_none()


async def update_order_status(
        db: AsyncSession,
        order_id: int,
        current_status: str,
        target_status: str,
) -> bool:
    result = await db.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.status == current_status,
        )
        .values(
            status=target_status,
        )
    )

    return result.rowcount > 0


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

async def pay_order(
    db: AsyncSession,
    order_id: int,
) -> bool:
    result = await db.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.status == "PENDING",
        )
        .values(
            status="PAID",
        )
    )

    return result.rowcount > 0