"""Task 1: price comparison APIs."""
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..auth import require_role
from ..db import get_db
from ..models import Platform, Product, ProductPrice, utc_iso
from ..pipeline.ingest import ingest

router = APIRouter(prefix="/api", tags=["compare"])


def offer_out(p: ProductPrice) -> dict:
    discount = 0
    if p.mrp_paise and p.mrp_paise > p.price_paise:
        discount = round((p.mrp_paise - p.price_paise) * 100 / p.mrp_paise)
    return {
        "platform": p.platform.name, "platform_code": p.platform.code,
        "price_paise": p.price_paise, "mrp_paise": p.mrp_paise,
        "discount_percent": discount, "available": p.available,
        "delivery_minutes": p.delivery_minutes,
        "last_updated": utc_iso(p.last_updated),
    }


@router.get("/platforms")
def platforms(db: Session = Depends(get_db)):
    return [{"code": p.code, "name": p.name} for p in db.scalars(select(Platform).order_by(Platform.id))]


@router.get("/compare")
def compare(
    q: str = Query("", max_length=100),
    platform: str | None = None,
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    in_stock: bool = False,
    sort: Literal["name", "price_asc", "price_desc"] = "name",
    db: Session = Depends(get_db),
):
    stmt = (select(Product).where(Product.vendor_id.is_(None))
            .options(selectinload(Product.prices).selectinload(ProductPrice.platform)))
    for word in q.split():  # every word must appear
        stmt = stmt.where(Product.name.ilike(f"%{word}%"))

    results = []
    for product in db.scalars(stmt):
        offers = [offer_out(p) for p in sorted(product.prices, key=lambda x: x.price_paise)]
        if platform:
            offers_in_scope = [o for o in offers if o["platform_code"] == platform]
        else:
            offers_in_scope = offers
        if in_stock:
            offers_in_scope = [o for o in offers_in_scope if o["available"]]
        buyable = [o["price_paise"] for o in offers_in_scope if o["available"]]
        lowest = min(buyable, default=None)  # out-of-stock items can't be "cheapest"
        if (in_stock or platform) and not offers_in_scope:
            continue
        if min_price is not None and (lowest is None or lowest < min_price * 100):
            continue
        if max_price is not None and (lowest is None or lowest > max_price * 100):
            continue
        for o in offers_in_scope:
            o["is_lowest"] = o["price_paise"] == lowest and o["available"]
        results.append({"id": product.id, "name": product.name, "image_url": product.image_url,
                        "category": product.category.name, "lowest_price_paise": lowest,
                        "offers": offers_in_scope})

    if sort == "name":
        results.sort(key=lambda r: r["name"])
    else:
        sign = 1 if sort == "price_asc" else -1
        # products with no stock anywhere go last
        results.sort(key=lambda r: (r["lowest_price_paise"] is None,
                                    sign * (r["lowest_price_paise"] or 0)))
    return results


@router.post("/compare/refresh", dependencies=[Depends(require_role("admin"))])
def refresh(db: Session = Depends(get_db)):
    return ingest(db)
