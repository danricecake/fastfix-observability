def database_check():
    from django.db import connection
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        return {"name": "database", "ok": True, "detail": "connected"}
    except Exception as e:
        return {"name": "database", "ok": False, "detail": str(e)}


def cache_check():
    from django.core.cache import cache
    try:
        cache.set("_healthz_probe", "1", timeout=5)
        ok = cache.get("_healthz_probe") == "1"
        return {"name": "cache", "ok": ok, "detail": "ok" if ok else "get/set mismatch"}
    except Exception as e:
        return {"name": "cache", "ok": False, "detail": str(e)}
