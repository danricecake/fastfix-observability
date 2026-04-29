import pytest
from django.utils import timezone
from fastfix_observability.models import ErrorEvent


@pytest.mark.django_db
def test_record_creates_new_event():
    e = ErrorEvent.record(fingerprint="fp1", level="ERROR", message="boom")
    assert e.pk is not None
    assert e.count == 1
    assert e.resolved is False


@pytest.mark.django_db
def test_record_deduplicates_within_60min_window():
    ErrorEvent.record(fingerprint="fp2", level="ERROR", message="boom")
    e2 = ErrorEvent.record(fingerprint="fp2", level="ERROR", message="boom")
    assert ErrorEvent.objects.filter(fingerprint="fp2").count() == 1
    assert e2.count == 2


@pytest.mark.django_db
def test_record_creates_new_when_resolved():
    e = ErrorEvent.record(fingerprint="fp3", level="ERROR", message="boom")
    e.resolved = True
    e.save()
    e2 = ErrorEvent.record(fingerprint="fp3", level="ERROR", message="boom again")
    assert ErrorEvent.objects.filter(fingerprint="fp3").count() == 2


@pytest.mark.django_db
def test_record_stores_context_fields():
    e = ErrorEvent.record(
        fingerprint="fp4", level="ERROR", message="boom",
        tenant_slug="acme", request_path="/jobs/1/", request_method="POST",
        user_id=99, exception_type="ValueError", file="core/views.py", line_number=42,
    )
    assert e.tenant_slug == "acme"
    assert e.line_number == 42
    assert e.exception_type == "ValueError"
