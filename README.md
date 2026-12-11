# QuickCart: price comparison + multi-vendor marketplace

**Stack:** React (Vite) · Python FastAPI · SQLAlchemy · PostgreSQL (SQLite for quick start) · Playwright · BeautifulSoup

> Comparison prices are **sample data**. The project does not scrape Blinkit or Zepto and does not bypass any anti-bot protection. See "Data collection".

## Run locally
Needs Python 3.11+ and Node 20.19+ (or 22.12+).

```bash
# 1. backend (terminal 1)
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # http://localhost:8000/docs

# 2. frontend (terminal 2)
cd frontend
npm install
npm run dev                      # http://localhost:5173
```
Without configuration the backend uses SQLite. For PostgreSQL: `docker compose up -d db`, then copy `.env.example` to `backend/.env`.

## Demo logins (only when `SEED_DEMO=true`)
| Role | Email | Password |
|---|---|---|
| Admin | admin@quickcart.dev | admin12345 (or your `ADMIN_PASSWORD`) |
| Customer | customer@quickcart.dev | customer123 |
| Vendor 1 | vendor1@quickcart.dev | vendor123 |
| Vendor 2 | vendor2@quickcart.dev | vendor123 |

If you copy `.env.example`, the admin password is whatever you set there. It is applied only when the database is first created.

## Features
- **Comparison:** search, platform and price filters, sorting, lowest price highlight, discount, stock, delivery time, last-fetched time.
- **Marketplace:** customer, vendor and admin roles; cart; checkout; order history; vendor approval; category management, and product edit/remove by admin.
- **Bonus:** vendor-wise order splitting, commission, mock settlement.

## Data collection
`backend/app/pipeline/` has one adapter per source type; all return the same `Offer` object.

| Adapter | Used for |
|---|---|
| `JsonFeedAdapter` | sample feed files in `backend/data/` (default) |
| `JsonApiAdapter` | paginated partner or official API, with rate limit, retry and 429 handling |
| `PlaywrightAdapter` + `parse_html` (BeautifulSoup) | JavaScript pages where automation is permitted; demonstrated on our own `/demo-store/` |

Playwright demo (backend running, virtualenv active):
```bash
playwright install chromium
cd backend && python -m app.pipeline.ingest --demo http://localhost:8000
```
For real Blinkit/Zepto data the correct route is written permission, a partner API or a licensed data feed; then only a new adapter is needed. A 401/403 stops the client; it does not try to get around it.

Prices refresh every `REFRESH_MINUTES` while the server runs. Product matching: same pack size and brand, then word overlap of at least 0.75; unmatched items are reported, not guessed.

## Database
```mermaid
erDiagram
  users ||--o| vendors : "is a"
  users ||--o{ orders : places
  vendors ||--o{ products : sells
  categories ||--o{ products : groups
  products ||--o| inventory : stock
  products ||--o{ product_prices : compared
  platforms ||--o{ product_prices : lists
  orders ||--o{ vendor_orders : "split into"
  vendors ||--o{ vendor_orders : fulfils
  vendor_orders ||--o{ order_items : contains
  products ||--o{ order_items : ordered
  orders ||--|| payments : "paid by"
  vendor_orders ||--|| commissions : charges
```

## API
Interactive docs at `/docs`.

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register`, `/login`, `GET /me` |
| Compare | `GET /api/compare`, `/platforms`, `POST /compare/refresh` (admin) |
| Shop | `GET /api/products`, `/products/{id}`, `/categories`, `POST/GET /api/orders` |
| Vendor | `GET/POST /api/vendor/products`, `PUT/DELETE /products/{id}`, `GET /orders`, `PATCH /orders/{id}`, `GET /earnings` |
| Admin | `/api/admin/vendors`, `/products`, `/categories`, `/orders`, `/settlements` |

## Tests
```bash
cd backend && python -m pytest -q
```
6 tests cover matching, comparison, adapters, role access, admin product edit, and the full order → commission → settlement flow. Run against SQLite and PostgreSQL 
during development.

## Deploy (for example Render or Railway)
1. Push to GitHub.
2. Create a PostgreSQL database and a web service from this repo (Dockerfile).
3. Set `DATABASE_URL`, `JWT_SECRET`, `ADMIN_PASSWORD`, and `SEED_DEMO` (`false` for a real deployment).

The Dockerfile has not been built or deployed yet (no Docker in the test environment). The Playwright demo (`--demo`) was run successfully: 15 of 15 offers parsed and matched.

## AI usage
Code was generated with an AI coding agent (Claude) and verified with tests and a browser run. Two real bugs found and fixed during testing:
1. SQLAlchemy defaulted to the `psycopg` (v3) driver while `psycopg2` was installed, so PostgreSQL failed to connect.
2. Timestamps were stored in the database server's local time (IST) but labelled UTC. Fixed with timezone-aware columns and a test.

## Known limitations
- Payments and settlement are simulated; no payment gateway.
- No database migrations (add Alembic before changing the schema in production).
- Token is kept in `localStorage`; an httpOnly cookie is safer for production.
- No login rate limiting, image upload or pagination on list APIs.
- With multiple server instances, move the scheduled refresh to one cron job.
- No native mobile app yet; the website is responsive and the REST API can serve one.
