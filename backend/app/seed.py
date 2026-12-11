"""First-run data. Safe to call on every start: it does nothing if data exists."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .config import ADMIN_EMAIL, ADMIN_PASSWORD
from .models import Category, Inventory, Platform, Product, User, Vendor
from .pipeline.ingest import PLATFORMS, ingest

CATALOGUE = [("Amul Milk 500ml", "Dairy", "milk"), ("Tata Salt 1kg", "Staples", "salt"),
             ("Aashirvaad Atta 5kg", "Staples", "atta"), ("Fortune Oil 1L", "Staples", "oil"),
             ("Maggi 70g", "Snacks", "noodles")]

VENDORS = [
    ("Ravi Kumar", "vendor1@quickcart.dev", "Ravi Kirana Store", [
        ("Basmati Rice 1kg", "Staples", 120, 40, "rice"), ("Toor Dal 1kg", "Staples", 165, 30, "dal"),
        ("Sunflower Oil 1L", "Staples", 150, 25, "oil")]),
    ("Meena Sharma", "vendor2@quickcart.dev", "Meena Fresh Mart", [
        ("Paneer 200g", "Dairy", 90, 20, "milk"), ("Potato Chips 100g", "Snacks", 40, 50, "chips"),
        ("Green Tea 25 bags", "Beverages", 135, 15, "tea")]),
]


def seed(db: Session, demo: bool = True) -> None:
    if db.scalar(select(User.id).limit(1)):
        return
    db.add(User(name="Admin", email=ADMIN_EMAIL.lower(), role="admin",
                password_hash=hash_password(ADMIN_PASSWORD)))
    categories = {n: Category(name=n) for n in ("Dairy", "Staples", "Snacks", "Beverages")}
    db.add_all(categories.values())
    db.add_all(Platform(code=c, name=n) for c, n in PLATFORMS.items())
    for name, category, image in CATALOGUE:
        db.add(Product(name=name, category=categories[category], image_url=f"/images/{image}.svg"))
    if demo:
        db.add(User(name="Asha Customer", email="customer@quickcart.dev", role="customer",
                    password_hash=hash_password("customer123")))
        for owner, email, shop, items in VENDORS:
            vendor = Vendor(shop_name=shop, status="approved",
                            user=User(name=owner, email=email, role="vendor",
                                      password_hash=hash_password("vendor123")))
            db.add(vendor)
            for name, category, price, qty, image in items:
                db.add(Product(vendor=vendor, name=name, category=categories[category],
                               price_paise=price * 100, image_url=f"/images/{image}.svg",
                               description=f"Sold by {shop}.", inventory=Inventory(quantity=qty)))
    db.commit()
    ingest(db)
