from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from models import Stock

from enum import Enum


class DeductResult(Enum):
    SUCCESS = "success"
    NOT_FOUND = "not_found"
    INACTIVE = "inactive"
    INSUFFICIENT_STOCK = "insufficient_stock"
    VERSION_CONFLICT = "version_conflict"


async def deduct_stock(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> bool:
    result = await db.execute(
        update(Stock)
        .where(
            Stock.id == stock_id,
            Stock.status == "ACTIVE",
            Stock.quantity >= quantity,
        )
        .values(
            quantity=Stock.quantity - quantity,
        )
    )

    return result.rowcount > 0


from sqlalchemy import select


async def deduct_stock_pessimistic(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> bool:
    result = await db.execute(
        select(Stock)
        .where(Stock.id == stock_id)
        .with_for_update()
    )

    stock = result.scalar_one_or_none()

    if stock is None:
        return False

    if stock.status != "ACTIVE":
        return False

    if stock.quantity < quantity:
        return False

    stock.quantity -= quantity

    return True


async def deduct_stock_optimistic(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> DeductResult:
    stock = await db.get(Stock, stock_id)

    if stock is None:
        return DeductResult.NOT_FOUND

    if stock.status != "ACTIVE":
        return DeductResult.INACTIVE

    if stock.quantity < quantity:
        return DeductResult.INSUFFICIENT_STOCK

    result = await db.execute(
        update(Stock)
        .where(
            Stock.id == stock_id,
            Stock.status == "ACTIVE",
            Stock.quantity >= quantity,
            Stock.version == stock.version,
        )
        .values(
            quantity=Stock.quantity - quantity,
            version=Stock.version + 1,
        )
    )

    if result.rowcount > 0:
        return DeductResult.SUCCESS

    return DeductResult.VERSION_CONFLICT

async def restore_stock(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> bool:
    result = await db.execute(
        update(Stock)
        .where(
            Stock.id == stock_id,
        )
        .values(
            quantity=Stock.quantity + quantity,
        )
    )

    return result.rowcount > 0