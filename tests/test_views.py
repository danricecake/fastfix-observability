import json
import pytest
from django.test import RequestFactory, override_settings
from fastfix_observability.views.health import health_view
from fastfix_observability.views.ops import ops_errors_view


# --- /healthz ---

@pytest.mark.django_db
def test_healthz_returns_200_when_db_ok():
    rf = RequestFactory()
    response = health_view(rf.get("/healthz"))
    assert response.status_code == 200
    data = json.loads(response.content)
    assert data["status"] == "ok"
    db_check = next(c for c in data["checks"] if c["name"] == "database")
    assert db_check["ok"] is True


@pytest.mark.django_db
def test_healthz_includes_cache_check():
    rf = RequestFactory()
    response = health_view(rf.get("/healthz"))
    data = json.loads(response.content)
    names = [c["name"] for c in data["checks"]]
    assert "cache" in names


@pytest.mark.django_db
@override_settings(FASTFIX_OBSERVABILITY={"HEALTH_CHECKS": ["tests.custom_check.my_check"]})
def test_healthz_calls_custom_check():
    import sys, types
    mod = types.ModuleType("tests.custom_check")
    mod.my_check = lambda: {"name": "custom", "ok": True, "detail": "fine"}
    sys.modules["tests.custom_check"] = mod
    rf = RequestFactory()
    response = health_view(rf.get("/healthz"))
    data = json.loads(response.content)
    names = [c["name"] for c in data["checks"]]
    assert "custom" in names


# --- /platform/ops/errors/ ---

@pytest.mark.django_db
def test_ops_errors_returns_403_without_token(monkeypatch):
    monkeypatch.setenv("OPS_AGENT_SECRET", "test-secret")
    rf = RequestFactory()
    response = ops_errors_view(rf.get("/platform/ops/errors/"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_ops_errors_returns_errors_with_valid_token(monkeypatch):
    monkeypatch.setenv("OPS_AGENT_SECRET", "test-secret")
    from fastfix_observability.models import ErrorEvent
    ErrorEvent.record(fingerprint="fp99", level="ERROR", message="test error")
    ErrorEvent.objects.filter(fingerprint="fp99").update(count=5)
    rf = RequestFactory()
    request = rf.get("/platform/ops/errors/", {"min_count": "1"})
    request.META["HTTP_AUTHORIZATION"] = "Bearer test-secret"
    response = ops_errors_view(request)
    assert response.status_code == 200
    data = json.loads(response.content)
    assert any(e["fingerprint"] == "fp99" for e in data["errors"])
