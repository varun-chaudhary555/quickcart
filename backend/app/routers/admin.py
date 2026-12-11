"""Task 2, admin side. The whole router requires the admin role."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import require_role
from ..db import get_db
from ..models import Category, Commission, Order, Product, Vendor, VendorOrder, now
from ..schemas import CategoryIn, ProductIn, VendorDecisionIn
from .shop import order_out, product_out
from .vendor import apply

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_role("admin"))])


@router.get("/vendors")
def vendors(db: Session = Depends(get_db)):
    return [{"id": v.id, "shop_name": v.shop_name, "owner": v.user.name, "email": v.user.email,
             "status": v.status, "commission_percent": v.commission_bps / 100}
            for v in db.scalars(select(Vendor).order_by(Vendor.id))]


@router.patch("/vendors/{vendor_id}")
def decide(vendor_id: int, body: VendorDecisionIn, db: Session = Depends(get_db)):
    vendor = db.get(Vendor, vendor_id)
    if vendor is None:
        raise HTTPException(404, "Vendor not found")
    vendor.status = body.status
    db.commit()
    return {"id": vendor.id, "status": vendor.status}


@router.get("/products")
def products(db: Session = Depends(get_db)):
    stmt = select(Product).where(Product.vendor_id.is_not(None), Product.is_active).order_by(Product.id)
    return [product_out(p) for p in db.scalars(stmt)]


@router.put("/products/{product_id}")
def edit_product(product_id: int, body: ProductIn, db: Session = Depends(get_db)):
    """Admin can fix any marketplace product (name, category, price, stock)."""
    product = db.get(Product, product_id)
    if product is None or product.vendor_id is None or not product.is_active:
        raise HTTPException(404, "Product not found")
    apply(db, product, body)
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.delete("/products/{product_id}", status_code=204)
def remove_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None or product.vendor_id is None:
        raise HTTPException(404, "Product not found")
    product.is_active = False
    db.commit()


def save_category(db: Session, category: Category) -> dict:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Category name already exists, or category is in use")
    return {"id": category.id, "name": category.name}


@router.post("/categories", status_code=201)
def add_category(body: CategoryIn, db: Session = Depends(get_db)):
    category = Category(name=body.name.strip())
    db.add(category)
    return save_category(db, category)


@router.put("/categories/{category_id}")
def rename_category(category_id: int, body: CategoryIn, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(404, "Category not found")
    category.name = body.name.strip()
    return save_category(db, category)


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(404, "Category not found")
    if db.scalar(select(func.count()).select_from(Product).where(Product.category_id == category_id)):
        raise HTTPException(409, "Category has products")
    db.delete(category)
    db.commit()


@router.get("/orders")
def orders(db: Session = Depends(get_db)):
    return [order_out(o) for o in db.scalars(select(Order).order_by(Order.id.desc()))]


@router.get("/settlements")
def settlements(db: Session = Depends(get_db)):
    rows = db.execute(select(Commission, VendorOrder)
                      .join(VendorOrder, Commission.vendor_order_id == VendorOrder.id)
                      .order_by(Commission.id.desc())).all()
    return [{"id": c.id, "order_id": v.order_id, "vendor": v.vendor.shop_name,
             "subtotal_paise": v.subtotal_paise, "commission_paise": c.commission_paise,
             "payout_paise": c.payout_paise, "status": c.status,
             "eligible": c.status == "pending" and v.status == "delivered"
             and v.order.payment.status == "paid"} for c, v in rows]


@router.post("/settlements/{commission_id}")
def settle(commission_id: int, db: Session = Depends(get_db)):
    """Mock payout: allowed only after delivery AND payment."""
    # row lock (PostgreSQL) so the same payout can't be settled twice
    commission = db.get(Commission, commission_id, with_for_update=True)
    if commission is None:
        raise HTTPException(404, "Not found")
    part = db.get(VendorOrder, commission.vendor_order_id)
    if commission.status != "pending" or part.status != "delivered" or part.order.payment.status != "paid":
        raise HTTPException(409, "Not eligible for settlement")
    commission.status, commission.settled_at = "settled", now()
    db.commit()
    return {"id": commission.id, "status": commission.status}
