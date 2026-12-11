"""Pipeline: fetch -> validate -> match to catalogue -> upsert price.

Run manually:  python -m app.pipeline.ingest
Playwright demo (API must be running):
               python -m app.pipeline.ingest --demo http://localhost:8000
"""
import logging
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models import Platform, Product, ProductPrice, now
from .adapters import JsonFeedAdapter, PlaywrightAdapter
from .matching import best_match

log = logging.getLogger("pipeline")

PLATFORMS = {"blinkit": "Blinkit", "zepto": "Zepto", "bigbasket": "BigBasket"}


def default_sources() -> dict:
    return {code: JsonFeedAdapter(f"{code}.json") for code in PLATFORMS}


def ingest(db: Session, sources: dict | None = None) -> dict:
    catalogue = dict(db.execute(
        select(Product.id, Product.name).where(Product.vendor_id.is_(None))).all())
    report = {}
    for code, adapter in (sources or default_sources()).items():
        platform = db.scalar(select(Platform).where(Platform.code == code))
        try:
            offers = adapter.fetch()
        except Exception as exc:  # one broken source must not stop the others
            log.exception("source %s failed", code)
            report[code] = {"error": str(exc)}
            continue
        updated, unmatched = 0, []
        for offer in offers:
            product_id = best_match(offer.name, catalogue)
            if product_id is None:
                unmatched.append(offer.name)  # kept for manual review, never guessed
                continue
            row = db.scalar(select(ProductPrice).where(
                ProductPrice.product_id == product_id,
                ProductPrice.platform_id == platform.id))
            if row is None:
                row = ProductPrice(product_id=product_id, platform_id=platform.id)
                db.add(row)
            row.source_name = offer.name
            row.price_paise = offer.price_paise
            row.mrp_paise = offer.mrp_paise
            row.available = offer.available
            row.delivery_minutes = offer.delivery_minutes
            row.last_updated = now()
            db.flush()
            updated += 1
        db.commit()
        report[code] = {"updated": updated, "unmatched": unmatched}
    return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sources = None
    if "--demo" in sys.argv:
        base = sys.argv[sys.argv.index("--demo") + 1].rstrip("/")
        sources = {c: PlaywrightAdapter(f"{base}/demo-store/{c}") for c in PLATFORMS}
    with SessionLocal() as session:
        print(ingest(session, sources))
