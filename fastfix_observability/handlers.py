import hashlib
import logging
import sys
import traceback as tb

from .context import get_request_meta

_SKIP_PREFIXES = ("django.db",)
_LEVEL_MAP = {"CRITICAL": "CRITICAL", "ERROR": "ERROR", "WARNING": "WARNING"}


class DatabaseErrorHandler(logging.Handler):
    def emit(self, record):
        if any(record.name.startswith(p) for p in _SKIP_PREFIXES):
            return
        try:
            self._persist(record)
        except Exception:
            print(f"[DatabaseErrorHandler] failed: {record.getMessage()}", file=sys.stderr)

    def _persist(self, record):
        from .models import ErrorEvent

        meta = get_request_meta()
        exc_info = record.exc_info
        exc_type = traceback_str = file_path = ""
        line_number = None

        if exc_info and exc_info[0]:
            exc_type = exc_info[0].__name__
            traceback_str = "".join(tb.format_exception(*exc_info))
            tb_obj = exc_info[2]
            while tb_obj and tb_obj.tb_next:
                tb_obj = tb_obj.tb_next
            if tb_obj:
                file_path = tb_obj.tb_frame.f_code.co_filename
                line_number = tb_obj.tb_lineno
        else:
            file_path = record.pathname
            line_number = record.lineno

        fingerprint_src = f"{record.name}:{record.levelname}:{exc_type}:{file_path}:{line_number or 0}"
        fingerprint = hashlib.sha256(fingerprint_src.encode()).hexdigest()[:32]

        ErrorEvent.record(
            fingerprint=fingerprint,
            level=_LEVEL_MAP.get(record.levelname, "ERROR"),
            message=record.getMessage(),
            traceback=traceback_str,
            exception_type=exc_type,
            file=file_path,
            line_number=line_number,
            request_path=meta.get("request_path") or "",
            request_method=meta.get("request_method") or "",
            user_id=meta.get("user_id"),
            tenant_slug=meta.get("tenant_slug") or "",
        )
