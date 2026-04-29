import threading

_local = threading.local()

_FIELDS = (
    "request_id",
    "user_id",
    "tenant_slug",
    "request_path",
    "request_method",
    "is_htmx",
    "post_keys",
)


def set_request_meta(
    *,
    request_id=None,
    user_id=None,
    tenant_slug=None,
    request_path=None,
    request_method=None,
    is_htmx=False,
    post_keys=None,
):
    _local.request_id = request_id
    _local.user_id = user_id
    _local.tenant_slug = tenant_slug
    _local.request_path = request_path
    _local.request_method = request_method
    _local.is_htmx = is_htmx
    _local.post_keys = post_keys if post_keys is not None else []


def get_request_meta():
    return {f: getattr(_local, f, None) for f in _FIELDS}


def clear_request_meta():
    for f in _FIELDS:
        setattr(_local, f, None)
