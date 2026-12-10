from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    age: int = Field(ge=1, le=120)
    email: EmailStr | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    age: int
    email: str | None

class UserUpdate(BaseModel):
    username: str | None = None
    age: int | None = Field(default=None, ge=1, le=120)
    email: EmailStr | None = None


class CreateOrderRequest(BaseModel):
    request_id: str
    user_id: int
    stock_id: int
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(gt=0)