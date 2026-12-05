# bikeshop-cashier
Arabic cashier and accounting system for a bike repair and parts shop, built with FastAPI, PostgreSQL, and HTML/CSS/JS.

## Initial setup

Set `DATABASE_URL` and `SECRET_KEY` in `.env`, apply the database migrations, then create the first owner:

```powershell
python -m alembic upgrade head
python -m api.scripts.create_owner --name "Shop Owner" --email owner@example.com
```

The script prompts for a password and creates the initial branch if needed. Start the API locally with `uvicorn api.index:app --reload`.

## Cashier transactions

After signing in, use the cashier page to record sales and purchases/expenses. The API stores sales as positive amounts and purchase types as negative amounts; employees and categories are scoped to the signed-in user's branch. Owners can manage sale categories with `GET/POST /api/categories` and `PUT /api/categories/{id}` (send `{"is_active": false}` to disable a category).

Apply schema changes with `python -m alembic upgrade head`. The cashier pages are `/cashier.html`, `/sale.html`, and `/purchase.html`; unauthenticated visits return to `/login.html`.

## Customer debts

The debts page is `/debts.html`. Record a debt against an existing or new customer; this records the original sale once. Customer balances and histories are available at `/customer.html?id=<customer_id>`. Payments are recorded as positive `debt_collection` transactions and do not count as additional sales or profit. The debt API includes `POST /api/debts`, `GET /api/customers`, `GET /api/customers/{id}`, `POST /api/customers/{id}/payments`, and `GET /api/debts/summary`.
