import importlib
import time
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from .. import checks as builtin_checks


@never_cache
def health_view(request):
    start = time.monotonic()
    results = [builtin_checks.database_check(), builtin_checks.cache_check()]
    cfg = getattr(settings, "FASTFIX_OBSERVABILITY", {})
    for dotted in cfg.get("HEALTH_CHECKS", []):
        module_path, _, attr = dotted.rpartition(".")
        fn = getattr(importlib.import_module(module_path), attr)
        results.append(fn())
    db_ok = next((r for r in results if r["name"] == "database"), {"ok": False})["ok"]
    return JsonResponse(
        {
            "status": "ok" if db_ok else "degraded",
            "duration_ms": round((time.monotonic() - start) * 1000),
            "checks": results,
        },
        status=200 if db_ok else 503,
    )
