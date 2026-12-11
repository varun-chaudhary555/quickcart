"""Data source adapters. Every source returns the same `Offer` shape.

Only permitted sources are used: partner/official JSON APIs, exported feeds, and pages
whose owner allows automation. No CAPTCHA or anti-bot circumvention.
"""
import asyncio
import json
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
USER_AGENT = "QuickCartBot/1.0 (+contact: admin@quickcart.dev)"


@dataclass
class Offer:
    name: str
    price_paise: int
    mrp_paise: int | None
    available: bool
    delivery_minutes: int | None


def to_paise(value) -> int:
    return round(float(str(value).replace("₹", "").replace(",", "").strip()) * 100)


def make_offer(raw: dict) -> Offer:
    price = to_paise(raw["price"])
    if price <= 0 or not str(raw["name"]).strip():
        raise ValueError(f"invalid record: {raw}")
    return Offer(
        name=str(raw["name"]).strip(),
        price_paise=price,
        mrp_paise=to_paise(raw["mrp"]) if raw.get("mrp") else None,
        available=bool(raw.get("available", True)),
        delivery_minutes=int(raw["delivery_minutes"]) if raw.get("delivery_minutes") else None,
    )


class JsonFeedAdapter:
    """Reads an exported feed file (used for the sample data)."""

    def __init__(self, filename: str):
        self.path = DATA_DIR / filename

    def fetch(self) -> list[Offer]:
        return [make_offer(r) for r in json.loads(self.path.read_text(encoding="utf-8"))]


class PoliteClient:
    """HTTP client with rate limiting, retries with backoff and a robots.txt check."""

    def __init__(self, min_gap: float = 1.0, retries: int = 3, transport=None):
        self.client = httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT},
                                   transport=transport)
        self.min_gap, self.retries, self._last = min_gap, retries, 0.0

    def allowed(self, url: str) -> bool:
        robots = RobotFileParser()
        res = self.client.get(urljoin(url, "/robots.txt"))
        if res.status_code == 404:
            return True
        if res.status_code != 200:
            return False
        robots.parse(res.text.splitlines())
        return robots.can_fetch(USER_AGENT, url)

    def get(self, url: str, **kwargs) -> httpx.Response:
        for attempt in range(1, self.retries + 1):
            time.sleep(max(0.0, self._last + self.min_gap - time.monotonic()))
            self._last = time.monotonic()
            try:
                res = self.client.get(url, **kwargs)
                if res.status_code in (401, 403):  # access denied: stop, do not work around it
                    raise PermissionError(f"{url} refused access ({res.status_code})")
                if res.status_code == 429 or res.status_code >= 500:
                    wait = float(res.headers.get("Retry-After", 2 ** attempt))
                    if attempt < self.retries:
                        time.sleep(min(wait, 60))
                        continue
                res.raise_for_status()
                return res
            except httpx.TransportError:
                if attempt == self.retries:
                    raise
                time.sleep(2 ** attempt)
        raise RuntimeError("unreachable")


class JsonApiAdapter:
    """Paginated JSON API: {"items": [...], "next_page": 2 | null}."""

    def __init__(self, url: str, client: PoliteClient | None = None, max_pages: int = 50):
        self.url, self.client, self.max_pages = url, client or PoliteClient(), max_pages

    def fetch(self) -> list[Offer]:
        offers, page = [], 1
        while page and page <= self.max_pages:
            body = self.client.get(self.url, params={"page": page}).json()
            offers += [make_offer(r) for r in body["items"]]
            page = body.get("next_page")
        return offers


def parse_html(html: str) -> tuple[list[Offer], str | None]:
    """BeautifulSoup parser for one listing page -> (offers, next page link)."""
    soup = BeautifulSoup(html, "html.parser")
    offers = []
    for card in soup.select("[data-testid=product-card]"):
        mrp = card.select_one(".mrp")
        offers.append(make_offer({
            "name": card.select_one(".name").get_text(),
            "price": card.select_one(".price").get_text(),
            "mrp": mrp.get_text() if mrp else None,
            "available": card.select_one(".out-of-stock") is None,
            "delivery_minutes": card.get("data-eta"),
        }))
    nxt = soup.select_one("a.next")
    return offers, nxt["href"] if nxt else None


class PlaywrightAdapter:
    """For JavaScript-rendered pages where automation is permitted (our demo store)."""

    def __init__(self, url: str, max_pages: int = 20):
        self.url, self.max_pages = url, max_pages

    def fetch(self) -> list[Offer]:
        return asyncio.run(self._fetch())

    async def _fetch(self) -> list[Offer]:
        from playwright.async_api import async_playwright  # optional dependency

        if not PoliteClient().allowed(self.url):
            raise PermissionError(f"robots.txt disallows {self.url}")
        offers, url = [], self.url
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(user_agent=USER_AGENT)
            for _ in range(self.max_pages):
                await page.goto(url)
                await page.wait_for_selector("[data-testid=product-card]")
                found, nxt = parse_html(await page.content())
                offers += found
                if not nxt:
                    break
                url = urljoin(url, nxt)
                await asyncio.sleep(1)  # rate limit
            await browser.close()
        return offers
