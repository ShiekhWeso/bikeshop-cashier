from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from api.database import get_db
from api.routers.auth import router as auth_router
from api.routers.categories import router as categories_router
from api.routers.debts import router as debts_router
from api.routers.transactions import router as transactions_router
import os
from api.config import settings

is_prod = settings.ENVIRONMENT == "production"
app = FastAPI(
    title="Bikeshop Cashier",
    docs_url=None if is_prod else "/docs",
    redoc_url=None,
    openapi_url=None if is_prod else "/openapi.json",
)
app.include_router(auth_router, prefix="/api")
app.include_router(categories_router, prefix="/api")
app.include_router(debts_router, prefix="/api")
app.include_router(transactions_router, prefix="/api")

@app.get("/api/health")
def health():
    return {"status": "ok"}

# Serves public/ locally and on the VPS (Vercel serves it by itself).
# Keep this last so it doesn't shadow /api routes.
PUBLIC = Path(__file__).resolve().parent.parent / "public"

@app.get("/api/db-check")
def db_check(db: Session = Depends(get_db)):
    db.execute(text("select 1"))
    return {"db": "ok"}

if not os.getenv("VERCEL"):
    app.mount("/", StaticFiles(directory=PUBLIC, html=True, check_dir=False), name="public")