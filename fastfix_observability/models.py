import datetime

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class ErrorEvent(models.Model):
    LEVEL_CHOICES = [("WARNING", "Warning"), ("ERROR", "Error"), ("CRITICAL", "Critical")]

    fingerprint = models.CharField(max_length=64, db_index=True)
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="ERROR")
    message = models.TextField()
    traceback = models.TextField(blank=True)
    exception_type = models.CharField(max_length=200, blank=True)
    file = models.CharField(max_length=500, blank=True)
    line_number = models.IntegerField(null=True, blank=True)
    request_path = models.CharField(max_length=500, blank=True)
    request_method = models.CharField(max_length=10, blank=True)
    user_id = models.IntegerField(null=True, blank=True)
    tenant_slug = models.CharField(max_length=100, blank=True, db_index=True)
    first_seen = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(default=timezone.now)
    count = models.IntegerField(default=1)
    resolved = models.BooleanField(default=False, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="resolved_errors",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-last_seen"]
        indexes = [
            models.Index(fields=["fingerprint"]),
            models.Index(fields=["resolved", "last_seen"]),
            models.Index(fields=["tenant_slug", "resolved"]),
            models.Index(fields=["level", "resolved"]),
        ]

    @classmethod
    def record(cls, *, fingerprint, level="ERROR", message, traceback="",
               exception_type="", file="", line_number=None,
               request_path="", request_method="", user_id=None, tenant_slug=""):
        window_start = timezone.now() - datetime.timedelta(hours=1)
        with transaction.atomic():
            existing = cls.objects.select_for_update().filter(
                fingerprint=fingerprint, last_seen__gte=window_start, resolved=False,
            ).first()
            if existing:
                existing.count += 1
                existing.last_seen = timezone.now()
                existing.save(update_fields=["count", "last_seen"])
                return existing
            return cls.objects.create(
                fingerprint=fingerprint, level=level, message=message,
                traceback=traceback, exception_type=exception_type, file=file,
                line_number=line_number, request_path=request_path,
                request_method=request_method, user_id=user_id, tenant_slug=tenant_slug,
            )
