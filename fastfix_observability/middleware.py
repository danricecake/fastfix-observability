import importlib
import uuid
from django.conf import settings
from .context import clear_request_meta, set_request_meta

_SENSITIVE_KEYS = {"password", "token", "secret", "csrf", "api_key", "authorization", "pin"}


class RequestMetaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        cfg = getattr(settings, "FASTFIX_OBSERVABILITY", {})
        getter_path = cfg.get("TENANT_SLUG_GETTER")
        if getter_path:
            module_path, _, attr = getter_path.rpartition(".")
            self._tenant_getter = getattr(importlib.import_module(module_path), attr)
        else:
            self._tenant_getter = None

    def __call__(self, request):
        request_id = str(uuid.uuid4())
        user_id = (
            request.user.id
            if hasattr(request, "user") and request.user.is_authenticated
            else None
        )
        tenant_slug = self._tenant_getter(request) if self._tenant_getter else None
        content_type = request.content_type or ""
        if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
            safe_post_keys = [k for k in request.POST if k.lower() not in _SENSITIVE_KEYS]
        else:
            safe_post_keys = []
        set_request_meta(
            request_id=request_id,
            user_id=user_id,
            tenant_slug=tenant_slug,
            request_path=request.path,
            request_method=request.method,
            is_htmx=request.headers.get("HX-Request") == "true",
            post_keys=safe_post_keys,
        )
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request_id
            return response
        finally:
            clear_request_meta()
