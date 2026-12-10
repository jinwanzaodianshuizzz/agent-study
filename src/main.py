from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from application.order_application import create_order, cancel_order, pay_order_application
from application.stock_application import purchase_stock
from application.user_application import register_user
from models import Base, User, Stock
from schemas import UserCreate, UserResponse, UserUpdate, CreateOrderRequest
from database import get_db, engine
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        print("初始化数据库")
        await conn.run_sync(Base.metadata.create_all)

    yield


app = FastAPI(lifespan=lifespan)


@app.get("/users")
async def get_users(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User))

    users = result.scalars().all()
    return users


@app.post("/users", response_model=UserResponse)
async def create_user_api(
        user_data: UserCreate,
        db: AsyncSession = Depends(get_db),
):
    user = await register_user(db, user_data)
    return user


@app.patch("/users/{user_id}", response_model=UserResponse)
async def update_user(
        user_id: int,
        user_data: UserUpdate,
        db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="用户不存在",
        )

    update_data = user_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(user, key, value)

    try:
        await db.commit()
        await db.refresh(user)
    except Exception:
        await db.rollback()
        raise

    return user


@app.delete("/users/{user_id}")
async def delete_user(
        user_id: int,
        db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="用户不存在",
        )

    try:
        await db.delete(user)
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return {
        "message": "用户删除成功",
        "user_id": user_id,
    }


@app.post("/stocks")
async def create_stock(
        db: AsyncSession = Depends(get_db),
):
    stock = Stock(
        product_name="iPhone",
        quantity=10,
        status="ACTIVE",
    )

    db.add(stock)
    await db.commit()
    await db.refresh(stock)

    return {
        "id": stock.id,
        "product_name": stock.product_name,
        "quantity": stock.quantity,
        "status": stock.status,
        "version": stock.version,
    }


@app.post("/stocks/{stock_id}/purchase")
async def purchase_stock_api(
        stock_id: int,
        quantity: int,
        db: AsyncSession = Depends(get_db),
):
    success = await purchase_stock(
        db=db,
        stock_id=stock_id,
        quantity=quantity,
    )

    return {
        "message": "扣减成功",
        "success": success,
    }


@app.post("/orders")
async def create_order_api(
        request: CreateOrderRequest,
        db: AsyncSession = Depends(get_db),
):
    try:
        order = await create_order(
            db=db,
            request_id=request.request_id,
            user_id=request.user_id,
            stock_id=request.stock_id,
            quantity=request.quantity,
            unit_price=request.unit_price,
        )

        return {
            "order_id": order.id,
            "order_no": order.order_no,
            "request_id": order.request_id,
            "quantity": order.quantity,
            "total_amount": str(order.total_amount),
            "status": order.status,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="订单数据冲突，请检查请求参数或订单状态",
        )

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="数据库操作失败",
        )


@app.post("/orders/{order_id}/cancel")
async def cancel_order_api(
        order_id: int,
        db: AsyncSession = Depends(get_db),
):
    try:
        order = await cancel_order(
            db=db,
            order_id=order_id,
        )

        return {
            "message": "订单取消成功",
            "order_id": order.id,
            "order_no": order.order_no,
            "status": order.status,
        }

    except ValueError as exc:
        message = str(exc)

        if message == "订单不存在":
            raise HTTPException(
                status_code=404,
                detail=message,
            )

        raise HTTPException(
            status_code=400,
            detail=message,
        )

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="数据库操作失败",
        )

@app.post("/orders/{order_id}/pay")
async def pay_order_api(
        order_id: int,
        db: AsyncSession = Depends(get_db),
):
    try:
        result = await pay_order_application(
            db=db,
            order_id=order_id,
        )

        return {
            "message": "订单支付成功",
            **result,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="数据库操作失败",
        )