import os
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
def ops_errors_view(request):
    secret = os.environ.get("OPS_AGENT_SECRET", "")
    auth = request.headers.get("Authorization", "")
    if not secret or auth != f"Bearer {secret}":
        return JsonResponse({"error": "forbidden"}, status=403)

    from ..models import ErrorEvent
    from django.utils.dateparse import parse_datetime

    since_str = request.GET.get("since", "")
    try:
        min_count = int(request.GET.get("min_count", 1))
    except (ValueError, TypeError):
        return JsonResponse({"error": "min_count must be an integer"}, status=400)
    qs = ErrorEvent.objects.filter(resolved=False, count__gte=min_count)
    if since_str:
        since = parse_datetime(since_str.replace("Z", "+00:00"))
        if since:
            qs = qs.filter(last_seen__gte=since)

    errors = [
        {
            "fingerprint": e.fingerprint,
            "exception_type": e.exception_type,
            "message": e.message,
            "traceback": e.traceback,
            "file": e.file,
            "line": e.line_number,
            "first_seen": e.first_seen.isoformat(),
            "last_seen": e.last_seen.isoformat(),
            "count": e.count,
            "tenant_slug": e.tenant_slug,
            "request_path": e.request_path,
            "request_method": e.request_method,
        }
        for e in qs.order_by("-count")[:200]
    ]
    return JsonResponse({"errors": errors})
