"""All settings come from environment variables (see .env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file() -> None:
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


_load_env_file()

# SQLite by default so the project runs with zero setup; set DATABASE_URL for PostgreSQL.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'quickcart.db'}")
# Hosts give "postgres://" or "postgresql://"; point SQLAlchemy at the psycopg 3 driver.
for _prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(_prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.removeprefix(_prefix)

JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-secret-change-me-in-production")
JWT_HOURS = int(os.getenv("JWT_HOURS", "12"))
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@quickcart.dev")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin12345")
SEED_DEMO = os.getenv("SEED_DEMO", "true").lower() == "true"
REFRESH_MINUTES = int(os.getenv("REFRESH_MINUTES", "15"))  # 0 disables the scheduler
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
