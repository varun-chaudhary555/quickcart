"""Task 2, vendor side: own products, own orders, own earnings."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..auth import approved_vendor
from ..db import get_db
from ..models import Category, Inventory, Order, Product, Vendor, VendorOrder
from ..schemas import ProductIn, StatusIn
from .shop import order_out, product_out

router = APIRouter(prefix="/api/vendor", tags=["vendor"])

# allowed status moves
FLOW = {"placed": {"accepted", "cancelled"}, "accepted": {"packed", "cancelled"},
        "packed": {"shipped"}, "shipped": {"delivered"}}


def own_product(db: Session, vendor: Vendor, product_id: int) -> Product:
    product = db.get(Product, product_id)
    # same 404 for "missing" and "not yours", so ids can't be probed
    if product is None or product.vendor_id != vendor.id or not product.is_active:
        raise HTTPException(404, "Product not found")
    return product


def apply(db: Session, product: Product, body: ProductIn) -> None:
    if db.get(Category, body.category_id) is None:
        raise HTTPException(422, "Unknown category")
    product.name, product.category_id = body.name.strip(), body.category_id
    product.description, product.image_url = body.description, body.image_url
    product.price_paise = round(body.price * 100)
    if product.inventory is None:
        product.inventory = Inventory(quantity=body.quantity)
    else:
        product.inventory.quantity = body.quantity


@router.get("/products")
def list_products(vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    stmt = select(Product).where(Product.vendor_id == vendor.id, Product.is_active).order_by(Product.id)
    return [product_out(p) for p in db.scalars(stmt)]


@router.post("/products", status_code=201)
def add_product(body: ProductIn, vendor: Vendor = Depends(approved_vendor),
                db: Session = Depends(get_db)):
    product = Product(vendor_id=vendor.id)
    apply(db, product, body)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.put("/products/{product_id}")
def edit_product(product_id: int, body: ProductIn, vendor: Vendor = Depends(approved_vendor),
                 db: Session = Depends(get_db)):
    product = own_product(db, vendor, product_id)
    apply(db, product, body)
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, vendor: Vendor = Depends(approved_vendor),
                   db: Session = Depends(get_db)):
    own_product(db, vendor, product_id).is_active = False  # old orders still reference it
    db.commit()


@router.get("/orders")
def orders(vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    stmt = select(VendorOrder).where(VendorOrder.vendor_id == vendor.id).order_by(VendorOrder.id.desc())
    return [order_out(v.order, only_vendor=vendor.id) | {"vendor_order_id": v.id}
            for v in db.scalars(stmt)]


@router.patch("/orders/{vendor_order_id}")
def set_status(vendor_order_id: int, body: StatusIn, vendor: Vendor = Depends(approved_vendor),
               db: Session = Depends(get_db)):
    part = db.get(VendorOrder, vendor_order_id)
    if part is None or part.vendor_id != vendor.id:
        raise HTTPException(404, "Order not found")
    # lock the parent order so two vendors cannot update its payment at the same time
    db.execute(select(Order.id).where(Order.id == part.order_id).with_for_update())
    db.refresh(part)
    old = part.status
    if body.status not in FLOW.get(old, set()):
        raise HTTPException(409, f"Cannot change status from {old} to {body.status}")
    # only succeeds if nobody changed the status in between
    changed = db.execute(update(VendorOrder)
                         .where(VendorOrder.id == part.id, VendorOrder.status == old)
                         .values(status=body.status))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Order was just updated, reload and try again")
    db.refresh(part)
    payment = part.order.payment
    if body.status == "cancelled":
        for item in part.items:  # restock
            db.execute(update(Inventory).where(Inventory.product_id == item.product_id)
                       .values(quantity=Inventory.quantity + item.quantity))
        part.commission.status = "void"
        if all(v.status == "cancelled" for v in part.order.vendor_orders):
            payment.status = "refunded" if payment.status == "paid" else "cancelled"
    # cash on delivery is collected once every live sub-order is delivered
    if payment.method == "cod" and payment.status == "pending":
        live = [v for v in part.order.vendor_orders if v.status != "cancelled"]
        if live and all(v.status == "delivered" for v in live):
            payment.status = "paid"
    db.commit()
    return {"id": part.id, "status": part.status}


@router.get("/earnings")
def earnings(vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    parts = db.scalars(select(VendorOrder).where(VendorOrder.vendor_id == vendor.id)).all()
    live = [p for p in parts if p.commission.status != "void"]
    return {
        "sales_paise": sum(p.subtotal_paise for p in live),
        "commission_paise": sum(p.commission.commission_paise for p in live),
        "settled_paise": sum(p.commission.payout_paise for p in live if p.commission.status == "settled"),
        "pending_paise": sum(p.commission.payout_paise for p in live if p.commission.status == "pending"),
    }
