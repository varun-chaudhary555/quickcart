import os
import tempfile
from datetime import datetime, timedelta, timezone

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/test.db")
os.environ["REFRESH_MINUTES"] = "0"

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.pipeline.adapters import JsonApiAdapter, PoliteClient, parse_html
from app.pipeline.matching import score


@pytest.fixture(scope="module")
def api():
    with TestClient(app) as client:
        yield client


def login(api, email, password):
    res = api.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_matching():
    assert score("Amul Taaza Toned Milk 500 ml", "Amul Milk 500ml") >= 0.75
    assert score("Tata Salt 1000 g", "Tata Salt 1kg") == 1
    assert score("Amul Milk 1L", "Amul Milk 500ml") == 0
    assert score("Mother Dairy Milk 500ml", "Amul Milk 500ml") == 0


def test_comparison(api):
    rows = api.get("/api/compare", params={"q": "amul milk"}).json()
    assert len(rows) == 1 and len(rows[0]["offers"]) == 3
    assert rows[0]["lowest_price_paise"] == 3200
    stamp = datetime.fromisoformat(rows[0]["offers"][0]["last_updated"])
    assert abs(datetime.now(timezone.utc) - stamp) < timedelta(minutes=5)
    assert [o["platform"] for o in rows[0]["offers"] if o["is_lowest"]] == ["Zepto"]
    # out-of-stock offer (142) must not count as lowest
    oil = api.get("/api/compare", params={"q": "oil"}).json()[0]
    assert oil["lowest_price_paise"] == 14500
    cheap = api.get("/api/compare", params={"sort": "price_desc", "max_price": 100}).json()
    assert [r["lowest_price_paise"] for r in cheap] == [3200, 2600, 1400]


def test_adapters():
    html = ('<div data-testid="product-card" data-eta="9"><span class="name">Maggi 70g</span>'
            '<span class="price">₹14</span></div><a class="next" href="?page=2">n</a>')
    offers, nxt = parse_html(html)
    assert offers[0].price_paise == 1400 and offers[0].delivery_minutes == 9 and nxt == "?page=2"

    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        page = int(request.url.params["page"])
        return httpx.Response(200, json={"items": [{"name": f"Item {page}", "price": 10}],
                                         "next_page": 2 if page == 1 else None})

    client = PoliteClient(min_gap=0, transport=httpx.MockTransport(handler))
    assert len(JsonApiAdapter("https://partner.test/p", client).fetch()) == 2

    blocked = PoliteClient(min_gap=0, transport=httpx.MockTransport(lambda r: httpx.Response(403)))
    with pytest.raises(PermissionError):
        blocked.get("https://partner.test/p")


def test_roles(api):
    customer = login(api, "customer@quickcart.dev", "customer123")
    assert api.get("/api/admin/vendors").status_code == 401
    assert api.get("/api/admin/vendors", headers=customer).status_code == 403
    bad = {"name": "x", "email": "nope", "password": "1", "role": "admin"}
    assert api.post("/api/auth/register", json=bad).status_code == 422


def test_marketplace_flow(api):
    admin = login(api, "admin@quickcart.dev", "admin12345")
    customer = login(api, "customer@quickcart.dev", "customer123")
    v1 = login(api, "vendor1@quickcart.dev", "vendor123")
    v2 = login(api, "vendor2@quickcart.dev", "vendor123")

    new = {"name": "New Vendor", "email": "new@shop.dev", "password": "password123",
           "role": "vendor", "shop_name": "New Shop"}
    token = {"Authorization": f"Bearer {api.post('/api/auth/register', json=new).json()['token']}"}
    assert api.get("/api/vendor/products", headers=token).status_code == 403
    vid = api.get("/api/admin/vendors", headers=admin).json()[-1]["id"]
    api.patch(f"/api/admin/vendors/{vid}", json={"status": "approved"}, headers=admin)
    body = {"name": "Honey 250g", "category_id": 1, "price": 99.5, "quantity": 2}
    created = api.post("/api/vendor/products", json=body, headers=token)
    assert created.status_code == 201
    pid = created.json()["id"]
    assert api.put(f"/api/vendor/products/{pid}", json=body, headers=v1).status_code == 404
    assert api.delete(f"/api/vendor/products/{pid}", headers=token).status_code == 204

    products = api.get("/api/products").json()
    a = next(p for p in products if p["name"] == "Basmati Rice 1kg")
    b = next(p for p in products if p["name"] == "Paneer 200g")
    address = "12 MG Road, Bengaluru 560001"

    too_many = {"items": [{"product_id": a["id"], "quantity": 1},
                          {"product_id": b["id"], "quantity": 50}], "address": address}
    assert api.post("/api/orders", json=too_many, headers=customer).status_code == 409
    assert api.get(f"/api/products/{a['id']}").json()["quantity"] == a["quantity"]  # rolled back

    res = api.post("/api/orders", headers=customer, json={
        "items": [{"product_id": a["id"], "quantity": 2}, {"product_id": b["id"], "quantity": 1}],
        "address": address})
    assert res.status_code == 201, res.text
    order = res.json()
    assert order["total_paise"] == 33000 and len(order["vendor_orders"]) == 2

    mine = api.get("/api/vendor/orders", headers=v1).json()[0]
    assert len(mine["vendor_orders"]) == 1  # vendor sees only own part
    part1 = mine["vendor_order_id"]
    part2 = api.get("/api/vendor/orders", headers=v2).json()[0]["vendor_order_id"]
    assert api.patch(f"/api/vendor/orders/{part1}", json={"status": "delivered"},
                     headers=v1).status_code == 409
    for status in ("accepted", "packed", "shipped", "delivered"):
        assert api.patch(f"/api/vendor/orders/{part1}", json={"status": status},
                         headers=v1).status_code == 200
    # second vendor cancels: stock returns, COD becomes paid for the delivered part
    api.patch(f"/api/vendor/orders/{part2}", json={"status": "cancelled"}, headers=v2)
    assert api.get(f"/api/products/{b['id']}").json()["quantity"] == b["quantity"]

    rows = api.get("/api/admin/settlements", headers=admin).json()
    due = next(r for r in rows if r["eligible"])
    assert due["commission_paise"] == 2400 and due["payout_paise"] == 21600
    assert api.post(f"/api/admin/settlements/{due['id']}", headers=admin).status_code == 200
    assert api.post(f"/api/admin/settlements/{due['id']}", headers=admin).status_code == 409


def test_admin_edits_product(api):
    admin = login(api, "admin@quickcart.dev", os.environ.get("ADMIN_PASSWORD", "admin12345"))
    vendor = login(api, "vendor1@quickcart.dev", "vendor123")
    product = api.get("/api/admin/products", headers=admin).json()[0]
    body = {"name": "Edited Rice 1kg", "category_id": product["category_id"], "price": 99.5,
            "quantity": 7, "description": "", "image_url": ""}
    assert api.put(f"/api/admin/products/{product['id']}", json=body, headers=vendor).status_code == 403
    res = api.put(f"/api/admin/products/{product['id']}", json=body, headers=admin)
    assert res.status_code == 200 and res.json()["price_paise"] == 9950 and res.json()["quantity"] == 7
    assert api.put("/api/admin/products/99999", json=body, headers=admin).status_code == 404
