"""Database schema. All money is stored as integer paise to avoid float rounding errors."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(value: datetime) -> str:
    """ISO time with offset. SQLite returns naive values, which we always saved as UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20))  # customer | vendor | admin
    created_at: Mapped[datetime] = mapped_column(default=now)
    vendor: Mapped["Vendor | None"] = relationship(back_populates="user")


class Vendor(Base):
    __tablename__ = "vendors"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    shop_name: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected
    commission_bps: Mapped[int] = mapped_column(default=1000)  # 1000 basis points = 10%
    user: Mapped[User] = relationship(back_populates="vendor")


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Product(Base):
    """vendor_id NULL = comparison catalogue item; otherwise a marketplace listing."""
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_id: Mapped[int | None] = mapped_column(ForeignKey("vendors.id"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(String(1000), default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    price_paise: Mapped[int | None]  # only for marketplace listings
    is_active: Mapped[bool] = mapped_column(default=True)  # soft delete
    vendor: Mapped[Vendor | None] = relationship()
    category: Mapped[Category] = relationship()
    inventory: Mapped["Inventory | None"] = relationship(cascade="all, delete-orphan")
    prices: Mapped[list["ProductPrice"]] = relationship(cascade="all, delete-orphan")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (CheckConstraint("quantity >= 0"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), unique=True)
    quantity: Mapped[int] = mapped_column(default=0)


class Platform(Base):
    __tablename__ = "platforms"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))


class ProductPrice(Base):
    """Latest price of one catalogue product on one platform."""
    __tablename__ = "product_prices"
    __table_args__ = (UniqueConstraint("product_id", "platform_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platforms.id"))
    source_name: Mapped[str] = mapped_column(String(200))  # name as written on the platform
    price_paise: Mapped[int]
    mrp_paise: Mapped[int | None]
    available: Mapped[bool] = mapped_column(default=True)
    delivery_minutes: Mapped[int | None]
    last_updated: Mapped[datetime] = mapped_column(default=now)
    platform: Mapped[Platform] = relationship()


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    address: Mapped[str] = mapped_column(String(500))
    total_paise: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=now)
    customer: Mapped[User] = relationship()
    vendor_orders: Mapped[list["VendorOrder"]] = relationship(back_populates="order")
    payment: Mapped["Payment"] = relationship()


class VendorOrder(Base):
    """Order splitting: one customer order becomes one sub-order per vendor."""
    __tablename__ = "vendor_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), index=True)
    subtotal_paise: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="placed")
    order: Mapped[Order] = relationship(back_populates="vendor_orders")
    vendor: Mapped[Vendor] = relationship()
    items: Mapped[list["OrderItem"]] = relationship()
    commission: Mapped["Commission"] = relationship()


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_order_id: Mapped[int] = mapped_column(ForeignKey("vendor_orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))  # snapshot at purchase time
    unit_price_paise: Mapped[int]  # snapshot at purchase time
    quantity: Mapped[int]


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), unique=True)
    method: Mapped[str] = mapped_column(String(20))  # cod | mock_online
    status: Mapped[str] = mapped_column(String(20))  # pending | paid | refunded | cancelled
    amount_paise: Mapped[int]


class Commission(Base):
    __tablename__ = "commissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_order_id: Mapped[int] = mapped_column(ForeignKey("vendor_orders.id"), unique=True)
    rate_bps: Mapped[int]
    commission_paise: Mapped[int]
    payout_paise: Mapped[int]  # subtotal - commission
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|settled|void
    settled_at: Mapped[datetime | None]
