# fastfix-observability

A lightweight Django observability package that captures error events, logs, and system health checks into a queryable database. Perfect for self-hosted or private cloud deployments.

## Features

- **Centralized Error Logging** — Capture WARNING, ERROR, and CRITICAL log entries into the database via a custom logging handler
- **Request Context** — Automatically attach request path, method, user ID, and tenant slug to error records
- **Error Deduplication** — Fingerprint-based grouping with 1-hour dedup window; errors increment a counter and update `last_seen`
- **Health Checks** — Built-in database and cache checks; pluggable custom health check endpoints
- **Ops Dashboard** — Simple JSON API at `/health/` for load balancers and monitoring tools
- **Error Resolution** — Mark errors as resolved; track who resolved them and when

## Installation

```bash
pip install "fastfix-observability @ git+https://github.com/Danricecake/fastfix-observability.git@v1.0"
```

## Quick Start — 8 Steps

### 1. Install the package
```bash
pip install "fastfix-observability @ git+https://github.com/Danricecake/fastfix-observability.git@v1.0"
```

### 2. Add to `INSTALLED_APPS`
```python
INSTALLED_APPS += [
    'fastfix_observability',
]
```

### 3. Run migrations
```bash
python manage.py migrate fastfix_observability
```

### 4. Add middleware
Insert **after** `AuthenticationMiddleware` to ensure `request.user` is available:
```python
MIDDLEWARE += [
    'fastfix_observability.middleware.RequestMetaMiddleware',
]
```

### 5. Add URLs
```python
urlpatterns += [
    path('', include('fastfix_observability.urls')),
]
```

This exposes:
- `GET /health/` — Health check JSON endpoint
- `GET /ops/errors/` — Error dashboard (requires `OPS_AGENT_SECRET`)

### 6. Configure logging handler
Add the `db_error` handler to your `LOGGING` config (see [Logging Configuration](#logging-configuration) below).

### 7. Set ops agent secret
```bash
export OPS_AGENT_SECRET="your-secret-here"
```

The ops views (`/ops/errors/`) require this header:
```
X-OPS-Agent-Secret: your-secret-here
```

### 8. (Optional) Configure tenant getter and custom health checks
See [Settings Reference](#settings-reference).

---

## Logging Configuration

Add this to your Django `settings.py`:

```python
LOGGING = {
    "version": 1,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
        "db_error": {
            "level": "ERROR",
            "class": "fastfix_observability.handlers.DatabaseErrorHandler",
        },
    },
    "root": {
        "handlers": ["console", "db_error"],
        "level": "INFO",
    },
}
```

Or target specific loggers:

```python
LOGGING = {
    "version": 1,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
        "db_error": {
            "level": "ERROR",
            "class": "fastfix_observability.handlers.DatabaseErrorHandler",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console", "db_error"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console", "db_error"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}
```

### How it works

1. When a log record reaches ERROR, WARNING, or CRITICAL level, `DatabaseErrorHandler.emit()` is called
2. The handler extracts request metadata (path, method, user, tenant) from thread-local storage
3. A **fingerprint** is computed from logger name, level, exception type, file, and line number
4. If an identical fingerprint was recorded in the last hour and is unresolved, the existing record's count and `last_seen` are updated
5. Otherwise, a new `ErrorEvent` is created
6. The handler silently fails; errors in the handler itself are printed to stderr and do not crash your app

---

## Settings Reference

Configure in `settings.py`:

```python
FASTFIX_OBSERVABILITY = {
    # (Optional) Dotted path to callable(request) -> str | None
    # Returns the tenant slug to attach to the error.
    # If not set, tenant_slug is left blank.
    'TENANT_SLUG_GETTER': 'myapp.tenants.get_tenant_slug',

    # (Optional) List of dotted paths to health check callables
    # Built-in checks (database, cache) always run.
    # Default: []
    'HEALTH_CHECKS': [
        'myapp.health.queue_depth',
        'myapp.health.external_api_status',
    ],
}
```

### Custom Health Check Signature

Each callable must return a dict:

```python
# myapp/health.py
def queue_depth():
    from django.core.cache import cache
    depth = cache.get('queue:depth', 0)
    return {
        'name': 'queue_depth',
        'ok': depth < 1000,
        'detail': f'{depth} pending tasks',
    }
```

Response structure:
- `name` (str) — unique identifier for this check
- `ok` (bool) — whether the check passed
- `detail` (str) — human-readable status or metric

### Tenant Slug Getter

If you use multi-tenancy, attach the tenant slug to errors:

```python
# myapp/tenants.py
def get_tenant_slug(request):
    """Return tenant slug from request, or None."""
    return getattr(request, 'tenant', {}).get('slug')
```

Then configure:
```python
FASTFIX_OBSERVABILITY = {
    'TENANT_SLUG_GETTER': 'myapp.tenants.get_tenant_slug',
}
```

---

## CRM Migration (--fake-initial)

If your app already has an `ErrorEvent` table from a previous implementation, run:

```bash
python manage.py migrate fastfix_observability --fake-initial
```

This marks the migration as applied without re-creating the table.

---

## API Reference

### ErrorEvent Model

```python
from fastfix_observability.models import ErrorEvent

# Record an error manually
ErrorEvent.record(
    fingerprint="abc123def456",
    level="ERROR",
    message="Database connection failed",
    traceback="...",
    exception_type="psycopg2.OperationalError",
    file="/app/handlers.py",
    line_number=42,
    request_path="/api/orders/",
    request_method="POST",
    user_id=123,
    tenant_slug="acme",
)

# Mark as resolved
error = ErrorEvent.objects.get(pk=1)
error.resolved = True
error.resolved_at = timezone.now()
error.resolved_by = request.user
error.notes = "Fixed in v2.1.0"
error.save()

# Query unresolved errors
recent = ErrorEvent.objects.filter(resolved=False).order_by('-last_seen')[:10]
```

### Health Check Endpoint

```bash
curl http://localhost:8000/health/
```

Response (200 or 503):
```json
{
  "status": "ok",
  "duration_ms": 12,
  "checks": [
    {
      "name": "database",
      "ok": true,
      "detail": "connected"
    },
    {
      "name": "cache",
      "ok": true,
      "detail": "connected"
    },
    {
      "name": "queue_depth",
      "ok": true,
      "detail": "142 pending tasks"
    }
  ]
}
```

Status code is **503 Service Unavailable** if the database check fails (indicating the app is unhealthy).

### Ops Error Dashboard

```bash
curl -H "X-OPS-Agent-Secret: your-secret" \
  http://localhost:8000/ops/errors/
```

Response: List of unresolved errors with counts and metadata (JSON). Useful for ops agents to monitor error rates.

---

## Testing

Run the test suite:

```bash
pip install -e ".[dev]"
pytest
```

Tests use an in-memory SQLite database and include:
- Request context capture
- Error deduplication logic
- Logging handler integration
- Health check aggregation
- Ops dashboard authentication

---

## Architecture Notes

### Thread-Local Request Context

`RequestMetaMiddleware` stores request metadata in thread-local storage (`contextvars`). When `DatabaseErrorHandler` emits a record, it retrieves this context via `get_request_meta()`. This ensures errors logged outside a request (e.g., management commands, signals) have blank request metadata.

### Error Fingerprinting

Fingerprints are computed from:
- Logger name
- Log level
- Exception type (or empty string)
- File path
- Line number

This ensures that identical errors from the same code location are grouped, even across deployments or code refactors.

### Deduplication Window

Errors are deduplicated over a **1-hour sliding window**. If an identical error occurs more than 1 hour after the last occurrence, it creates a new `ErrorEvent`. This prevents unbounded record growth while keeping related errors grouped.

---

## License

MIT (or your preferred license)

## Contributing

Contributions welcome. Please open an issue or PR on [GitHub](https://github.com/Danricecake/fastfix-observability).

## Support

For bugs, questions, or feature requests, open an issue on [GitHub](https://github.com/Danricecake/fastfix-observability/issues).
