"""A tiny JavaScript-rendered, paginated shop that WE own, to demonstrate Playwright."""
import json

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse

from .pipeline.adapters import DATA_DIR
from .pipeline.ingest import PLATFORMS

router = APIRouter(tags=["demo store"])
PAGE_SIZE = 3


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nAllow: /demo-store/\n"


@router.get("/demo-store/{code}", response_class=HTMLResponse)
def listing(code: str, page: int = Query(1, ge=1)):
    if code not in PLATFORMS:
        raise HTTPException(404, "Unknown store")
    items = json.loads((DATA_DIR / f"{code}.json").read_text(encoding="utf-8"))
    chunk = items[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    has_next = page * PAGE_SIZE < len(items)
    data = json.dumps(chunk).replace("<", "\\u003c")
    next_link = f'<a class="next" href="?page={page + 1}">Next</a>' if has_next else ""
    return f"""<!doctype html><meta charset="utf-8"><title>Demo store: {PLATFORMS[code]}</title>
<h1>{PLATFORMS[code]} (demo store with sample data)</h1><div id="list"></div>{next_link}
<script>
for (const p of {data}) {{
  const card = document.createElement('div');
  card.dataset.testid = 'product-card'; card.dataset.eta = p.delivery_minutes;
  const add = (cls, text) => {{ const s = document.createElement('span');
    s.className = cls; s.textContent = text + ' '; card.append(s); }};
  add('name', p.name); add('price', '₹' + p.price);
  if (p.mrp) add('mrp', '₹' + p.mrp);
  if (p.available === false) add('out-of-stock', 'Out of stock');
  document.getElementById('list').append(card);
}}
</script>"""
