from fastfix_observability.context import clear_request_meta, get_request_meta, set_request_meta


def test_set_and_get_fields():
    set_request_meta(request_id="abc", user_id=42, tenant_slug="acme",
                     request_path="/jobs/", request_method="POST")
    meta = get_request_meta()
    assert meta["request_id"] == "abc"
    assert meta["user_id"] == 42
    assert meta["tenant_slug"] == "acme"
    assert meta["request_path"] == "/jobs/"
    assert meta["request_method"] == "POST"


def test_get_before_set_returns_nones():
    clear_request_meta()
    meta = get_request_meta()
    assert meta["request_id"] is None
    assert meta["user_id"] is None
    assert meta["tenant_slug"] is None


def test_clear_resets_all_fields():
    set_request_meta(request_id="x", user_id=1, tenant_slug="t")
    clear_request_meta()
    meta = get_request_meta()
    assert meta["request_id"] is None
    assert meta["user_id"] is None
    assert meta["tenant_slug"] is None


def test_is_htmx_defaults_to_false():
    clear_request_meta()
    assert get_request_meta()["is_htmx"] is None or get_request_meta()["is_htmx"] == False


def test_post_keys_defaults_to_empty_list():
    clear_request_meta()
    assert get_request_meta()["post_keys"] == [] or get_request_meta()["post_keys"] is None
