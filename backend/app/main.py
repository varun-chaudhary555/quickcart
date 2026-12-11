import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import demo_store
from .config import BASE_DIR, CORS_ORIGINS, REFRESH_MINUTES, SEED_DEMO
from .db import Base, SessionLocal, engine
from .pipeline.ingest import ingest
from .routers import admin, auth, compare, shop, vendor
from .seed import seed

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")


def refresh_once():
    with SessionLocal() as db:
        log.info("price refresh: %s", ingest(db))


async def scheduler():
    """Scheduled data refresh. With many servers, move this to a single cron job."""
    while True:
        await asyncio.sleep(REFRESH_MINUTES * 60)
        try:
            await asyncio.to_thread(refresh_once)
        except Exception:
            log.exception("scheduled refresh failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db, demo=SEED_DEMO)
    task = asyncio.create_task(scheduler()) if REFRESH_MINUTES > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="QuickCart API", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(Exception)
async def unexpected_error(_: Request, exc: Exception):
    log.exception("unhandled error", exc_info=exc)
    return JSONResponse({"detail": "Something went wrong on the server"}, status_code=500)


for module in (auth, compare, shop, vendor, admin, demo_store):
    app.include_router(module.router)


@app.get("/api/health")
def health():
    return {"ok": True}


# Production: serve the built React app from the same server.
dist = BASE_DIR.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
