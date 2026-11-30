# Database Design

```text
users 1 ─── * wallets
users 1 ─── * categories (custom; system categories have no owner)
users 1 ─── * transactions * ─── 1 wallets
                         * ─── 1 categories
users 1 ─── * budgets * ─── 1 categories
```

| Table | Main fields and invariants |
|---|---|
| `users` | Unique email, full name, bcrypt password hash, UTC creation time |
| `wallets` | Owner, unique name per owner, non-negative integer opening balance |
| `categories` | Optional owner (`NULL` means built-in), `income` or `expense`, icon and color |
| `transactions` | Owner, wallet, category, matching type, positive integer amount, date and note |
| `budgets` | Owner, expense category, `YYYY-MM` period, positive integer limit; unique by owner/category/month |

Wallet balances are derived, not stored:
`initial_balance + income transactions - expense transactions`. This avoids
drift between a cached balance and the ledger.

The application enables SQLite foreign-key enforcement. The schema is also
compatible with PostgreSQL when `DATABASE_URL` is changed to a PostgreSQL SQLAlchemy
URL and an appropriate driver is installed.
