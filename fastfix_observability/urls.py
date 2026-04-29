from django.urls import path
from .views.health import health_view
from .views.ops import ops_errors_view

urlpatterns = [
    path("healthz", health_view, name="fastfix_observability_healthz"),
    path("platform/ops/errors/", ops_errors_view, name="fastfix_observability_ops_errors"),
]
