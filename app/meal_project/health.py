import logging

from django.http import HttpResponse
from django.views.decorators.http import require_http_methods

logger = logging.getLogger(__name__)


@require_http_methods(["GET", "HEAD"])
def health(request):
    """Lightweight liveness endpoint for monitors and uptime checks."""
    logger.info(
        "health check method=%s forwarded_for=%s real_ip=%s user_agent=%s",
        request.method,
        request.headers.get("X-Forwarded-For", "-"),
        request.headers.get("X-Real-IP", "-"),
        request.headers.get("User-Agent", "-"),
    )
    return HttpResponse(status=200)
