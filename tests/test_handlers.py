import logging
import pytest
from fastfix_observability.handlers import DatabaseErrorHandler
from fastfix_observability.models import ErrorEvent


@pytest.mark.django_db
def test_handler_creates_error_event_with_exception():
    handler = DatabaseErrorHandler()
    handler.setLevel(logging.ERROR)
    logger = logging.getLogger("test.ops.handler")
    logger.propagate = False
    logger.handlers = []
    logger.addHandler(handler)
    try:
        try:
            raise ValueError("deliberate test error")
        except ValueError:
            logger.error("Test error", exc_info=True)
    finally:
        logger.removeHandler(handler)
    assert ErrorEvent.objects.filter(exception_type="ValueError").exists()
    e = ErrorEvent.objects.get(exception_type="ValueError")
    assert "deliberate test error" in e.traceback
    assert "test_handlers" in e.file


@pytest.mark.django_db
def test_handler_skips_django_db_loggers():
    handler = DatabaseErrorHandler()
    handler.setLevel(logging.ERROR)
    db_logger = logging.getLogger("django.db.backends")
    db_logger.propagate = False
    db_logger.handlers = []
    db_logger.addHandler(handler)
    try:
        db_logger.error("DB query error - should not persist")
    finally:
        db_logger.removeHandler(handler)
    assert not ErrorEvent.objects.filter(message="DB query error - should not persist").exists()


@pytest.mark.django_db
def test_handler_never_raises_on_broken_db(monkeypatch):
    from fastfix_observability import models
    def boom(**kw):
        raise Exception("db down")
    monkeypatch.setattr(models.ErrorEvent, "record", staticmethod(boom))
    handler = DatabaseErrorHandler()
    record = logging.LogRecord("x", logging.ERROR, "", 0, "msg", (), None)
    handler.emit(record)  # must not raise
