# Architecture

The API uses FastAPI for routing, validation, and OpenAPI generation; Pydantic
request/response models form the HTTP boundary; SQLAlchemy maps the domain
entities; and SQLite is the local default database.

```text
HTTP client
    │
    ▼
FastAPI routes ── request/response validation and JWT user dependency
    │
    ▼
SQLAlchemy session ── ownership-scoped queries and database constraints
    │
    ▼
SQLite (local) / PostgreSQL (configured deployment)
```

Authentication uses bcrypt password hashes and short-lived HS256 access tokens.
Each protected route derives the owner from the token rather than trusting a
client-supplied user ID. Categories are either built-in shared rows or private
rows owned by the current user.

For this learning project, SQLAlchemy creates missing tables at application
startup to keep local setup simple. For a production deployment, replace
startup schema creation with reviewed Alembic migrations and configure
`SECRET_KEY`, database credentials, HTTPS, and allowed CORS origins through the
deployment environment.
