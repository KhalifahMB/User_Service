# users/middleware.py
import logging
import uuid

logger = logging.getLogger(__name__)

class CorrelationIdMiddleware:
    """
    Adds X-Correlation-ID to request and attaches it to the logger extra context.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.correlation_id = correlation_id
        # attach to log records via extra
        logger.info(f"Incoming request {request.method} {request.get_full_path()}", extra={"correlation_id": correlation_id})
        response = self.get_response(request)
        response["X-Correlation-ID"] = correlation_id
        return response
