import pytest
from django.test import RequestFactory, override_settings
from fastfix_observability.middleware import RequestMetaMiddleware
from fastfix_observability.context import get_request_meta


def make_middleware(get_response=None):
    if get_response is None:
        def get_response(r):
            from django.http import HttpResponse
            return HttpResponse()
    return RequestMetaMiddleware(get_response)


def test_stores_request_path_and_method():
    captured = {}
    def get_response(r):
        from django.http import HttpResponse
        captured.update(get_request_meta())
        return HttpResponse()
    rf = RequestFactory()
    RequestMetaMiddleware(get_response)(rf.post("/jobs/1/complete/"))
    assert captured["request_path"] == "/jobs/1/complete/"
    assert captured["request_method"] == "POST"


def test_clears_meta_after_response():
    mw = make_middleware()
    rf = RequestFactory()
    mw(rf.get("/"))
    assert get_request_meta()["request_path"] is None


def test_sets_x_request_id_header():
    mw = make_middleware()
    rf = RequestFactory()
    response = mw(rf.get("/"))
    assert "X-Request-ID" in response


@override_settings(FASTFIX_OBSERVABILITY={"TENANT_SLUG_GETTER": "tests.helpers.get_slug"})
def test_tenant_slug_getter_called():
    import sys, types
    mod = types.ModuleType("tests.helpers")
    mod.get_slug = lambda request: "test-tenant"
    sys.modules["tests.helpers"] = mod
    captured = {}
    def get_response(r):
        from django.http import HttpResponse
        captured.update(get_request_meta())
        return HttpResponse()
    RequestMetaMiddleware(get_response)(RequestFactory().get("/"))
    assert captured["tenant_slug"] == "test-tenant"


def test_clears_meta_after_exception():
    def get_response(r):
        raise RuntimeError("boom")
    mw = make_middleware(get_response)
    rf = RequestFactory()
    with pytest.raises(RuntimeError):
        mw(rf.get("/"))
    assert get_request_meta()["request_path"] is None
