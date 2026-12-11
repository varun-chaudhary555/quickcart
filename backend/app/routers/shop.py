"""Task 2, customer side: catalogue, checkout with order splitting, order history."""
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..auth import require_role
from ..db import get_db
from ..models import (Category, Commission, Inventory, Order, OrderItem, Payment, Product,
                      User, Vendor, VendorOrder, now, utc_iso)
from ..schemas import CheckoutIn

router = APIRouter(prefix="/api", tags=["shop"])


def product_out(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "description": p.description, "image_url": p.image_url,
            "price_paise": p.price_paise, "quantity": p.inventory.quantity if p.inventory else 0,
            "category_id": p.category_id, "category": p.category.name,
            "vendor": p.vendor.shop_name if p.vendor else None}


def order_out(o: Order, only_vendor: int | None = None) -> dict:
    parts = [v for v in o.vendor_orders if only_vendor in (None, v.vendor_id)]
    return {
        "id": o.id, "created_at": utc_iso(o.created_at),
        "customer": o.customer.name, "address": o.address, "total_paise": o.total_paise,
        "payment": {"method": o.payment.method, "status": o.payment.status},
        "vendor_orders": [{
            "id": v.id, "vendor": v.vendor.shop_name, "status": v.status,
            "subtotal_paise": v.subtotal_paise,
            "items": [{"name": i.product_name, "quantity": i.quantity,
                       "unit_price_paise": i.unit_price_paise} for i in v.items],
        } for v in parts],
    }


def visible_products():
    return (select(Product).join(Vendor, Product.vendor_id == Vendor.id)
            .where(Product.is_active, Vendor.status == "approved"))


@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.scalars(select(Category).order_by(Category.name))]


@router.get("/products")
def products(q: str = Query("", max_length=100), category_id: int | None = None,
             db: Session = Depends(get_db)):
    stmt = visible_products().order_by(Product.name)
    if q:
        stmt = stmt.where(Product.name.ilike(f"%{q}%"))
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    return [product_out(p) for p in db.scalars(stmt)]


@router.get("/products/{product_id}")
def product_detail(product_id: int, db: Session = Depends(get_db)):
    product = db.scalar(visible_products().where(Product.id == product_id))
    if product is None:
        raise HTTPException(404, "Product not found")
    return product_out(product)


@router.post("/orders", status_code=201)
def checkout(body: CheckoutIn, user: User = Depends(require_role("customer")),
             db: Session = Depends(get_db)):
    """Everything happens in ONE transaction: any failure rolls back stock and order."""
    wanted: dict[int, int] = defaultdict(int)
    for item in body.items:
        wanted[item.product_id] += item.quantity

    by_vendor: dict[int, list[tuple[Product, int]]] = defaultdict(list)
    for product_id, qty in sorted(wanted.items()):  # fixed lock order avoids deadlocks
        product = db.scalar(visible_products().where(Product.id == product_id))
        if product is None:
            db.rollback()
            raise HTTPException(404, f"Product {product_id} is not available")
        # Conditional update: two buyers can never oversell the last unit.
        reserved = db.execute(update(Inventory)
                              .where(Inventory.product_id == product_id, Inventory.quantity >= qty)
                              .values(quantity=Inventory.quantity - qty))
        if reserved.rowcount != 1:
            name = product.name
            db.rollback()
            raise HTTPException(409, f"Not enough stock for {name}")
        by_vendor[product.vendor_id].append((product, qty))

    # Prices always come from the database, never from the browser.
    total = sum(p.price_paise * q for lines in by_vendor.values() for p, q in lines)
    paid = body.payment_method == "mock_online"
    order = Order(customer_id=user.id, address=body.address, total_paise=total,
                  payment=Payment(method=body.payment_method, amount_paise=total,
                                  status="paid" if paid else "pending"))
    for vendor_id, lines in by_vendor.items():
        vendor = db.get(Vendor, vendor_id)
        subtotal = sum(p.price_paise * q for p, q in lines)
        commission = (subtotal * vendor.commission_bps + 5000) // 10000  # round half up
        order.vendor_orders.append(VendorOrder(
            vendor_id=vendor_id, subtotal_paise=subtotal,
            items=[OrderItem(product_id=p.id, product_name=p.name,
                             unit_price_paise=p.price_paise, quantity=q) for p, q in lines],
            commission=Commission(rate_bps=vendor.commission_bps, commission_paise=commission,
                                  payout_paise=subtotal - commission)))
    order.created_at = now()
    db.add(order)
    db.commit()
    db.expire_all()
    return order_out(db.get(Order, order.id))


@router.get("/orders")
def my_orders(user: User = Depends(require_role("customer")), db: Session = Depends(get_db)):
    stmt = select(Order).where(Order.customer_id == user.id).order_by(Order.id.desc())
    return [order_out(o) for o in db.scalars(stmt)]
