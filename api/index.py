from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Bikeshop Cashier")

@app.get("/api/health")
def health():
    return {"status": "ok"}

# Serves public/ locally and on the VPS (Vercel serves it by itself).
# Keep this last so it doesn't shadow /api routes.
PUBLIC = Path(__file__).resolve().parent.parent / "public"
app.mount("/", StaticFiles(directory=PUBLIC, html=True, check_dir=False), name="public")