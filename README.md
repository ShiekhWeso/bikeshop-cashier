# bikeshop-cashier
Arabic cashier and accounting system for a bike repair and parts shop, built with FastAPI, PostgreSQL, and HTML/CSS/JS.

## Initial setup

Set `DATABASE_URL` and `SECRET_KEY` in `.env`, apply the database migrations, then create the first owner:

```powershell
python -m alembic upgrade head
python -m api.scripts.create_owner --name "Shop Owner" --email owner@example.com
```

The script prompts for a password and creates the initial branch if needed. Start the API locally with `uvicorn api.index:app --reload`.
