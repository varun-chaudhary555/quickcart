"""Request bodies. Pydantic validates every input before our code runs."""
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Literal["customer", "vendor"] = "customer"  # admin can never self-register
    shop_name: str | None = Field(default=None, max_length=150)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category_id: int
    description: str = Field(default="", max_length=1000)
    image_url: str = Field(default="", max_length=500, pattern=r"^$|^https?://|^/")
    price: float = Field(gt=0, le=1_000_000, description="Price in rupees")
    quantity: int = Field(ge=0, le=1_000_000)


class CartItem(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=50)


class CheckoutIn(BaseModel):
    items: list[CartItem] = Field(min_length=1, max_length=50)
    address: str = Field(min_length=10, max_length=500)
    payment_method: Literal["cod", "mock_online"] = "cod"


class StatusIn(BaseModel):
    status: Literal["accepted", "packed", "shipped", "delivered", "cancelled"]


class VendorDecisionIn(BaseModel):
    status: Literal["approved", "rejected"]


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
