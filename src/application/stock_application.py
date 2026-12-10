from sqlalchemy.ext.asyncio import AsyncSession
from services.stock_service import deduct_stock, deduct_stock_pessimistic, deduct_stock_optimistic, \
    DeductResult
import asyncio


async def purchase_stock(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> bool:
    async with db.begin():
        success = await deduct_stock(
            db=db,
            stock_id=stock_id,
            quantity=quantity,
        )

        if not success:
            raise ValueError("商品不存在、已下架或库存不足")

        return success


async def purchase_stock_pessimistic(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> bool:
    async with db.begin():
        success = await deduct_stock_pessimistic(
            db=db,
            stock_id=stock_id,
            quantity=quantity,
        )

        if not success:
            raise ValueError("商品不存在、已下架或库存不足")

        return success


async def purchase_stock_optimistic(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
) -> bool:
    async with db.begin():
        result = await deduct_stock_optimistic(
            db=db,
            stock_id=stock_id,
            quantity=quantity,
        )

        if result != DeductResult.SUCCESS:
            raise ValueError(result.value)

        return True


async def purchase_stock_optimistic_with_retry(
        db: AsyncSession,
        stock_id: int,
        quantity: int,
        max_retries: int = 20,
) -> bool:
    async with db.begin():
        for attempt in range(max_retries + 1):
            result = await deduct_stock_optimistic(
                db=db,
                stock_id=stock_id,
                quantity=quantity,
            )
            if result == DeductResult.SUCCESS:
                return True

            if result != DeductResult.VERSION_CONFLICT:
                raise ValueError(result.value)

            if attempt == max_retries:
                raise ValueError("版本冲突，重试次数已耗尽")

                # 让出执行权，避免立即连续竞争
            await asyncio.sleep(0.01)
    return False
