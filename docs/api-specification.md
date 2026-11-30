# REST API Specification

Base URL: `/api/v1`. Interactive OpenAPI documentation is available at `/docs`.
Protected endpoints require `Authorization: Bearer <access_token>`.

## Conventions

- Money is a positive or non-negative integer in the user's currency (VND by default); floating-point inputs are rejected.
- Transaction dates use ISO `YYYY-MM-DD`; budget months use `YYYY-MM`.
- Private resources owned by another user are returned as `404` to avoid exposing their existence.
- Errors use `{"detail": ..., "code": ...}`.
- Collections are paginated with `page` (1-based) and `page_size` (maximum 100).

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| GET | `/health` | No | Health check |
| POST | `/api/v1/auth/register` | No | Create an account |
| POST | `/api/v1/auth/login` | No | Exchange credentials for an access token |
| GET | `/api/v1/auth/me` | Yes | Get the current profile |
| GET, POST | `/api/v1/wallets` | Yes | List wallets / create a wallet |
| GET, POST | `/api/v1/categories` | Yes | List system and own categories / add a category |
| GET | `/api/v1/transactions` | Yes | Filter and page through transactions |
| POST | `/api/v1/transactions` | Yes | Create an income or expense |
| GET, PATCH, DELETE | `/api/v1/transactions/{id}` | Yes | Read, update, or remove an owned transaction |
| GET, POST | `/api/v1/budgets` | Yes | Read monthly budget progress / create a budget |
| GET | `/api/v1/reports/summary` | Yes | Get monthly income, expense, and net totals |

### Request examples

Register:

```json
{
  "email": "an@example.com",
  "full_name": "An Nguyen",
  "password": "StrongPass123"
}
```

Create a transaction:

```json
{
  "wallet_id": 1,
  "category_id": 3,
  "type": "expense",
  "amount": 85000,
  "transaction_date": "2026-11-20",
  "note": "Lunch"
}
```

Filter transactions with `type`, `category_id`, `wallet_id`, `date_from`, and
`date_to`, for example:
`GET /api/v1/transactions?type=expense&date_from=2026-11-01&page=1&page_size=20`.

Create a budget with `category_id`, `month`, and `limit_amount`. Budget progress
is returned by `GET /api/v1/budgets?month=2026-11`, including `spent`,
`remaining`, `percent_used`, and `is_over_budget`.

## Important status codes

`201` created, `204` deleted, `401` missing/invalid token, `404` missing or
not-owned resource, `409` duplicate email/wallet/budget, and `422` invalid
input or mismatched category/transaction types.
