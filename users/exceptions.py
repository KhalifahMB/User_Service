# users/exceptions.py
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        # Unhandled exception -> 500
        return Response({
            "success": False,
            "data": None,
            "error": "internal_server_error",
            "message": str(exc),
            "meta": None
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    # Format DRF exception response
    detail = response.data
    # Try to get a message string
    message = detail
    return Response({
        "success": False,
        "data": None,
        "error": "bad_request" if response.status_code == 400 else "error",
        "message": detail,
        "meta": None
    }, status=response.status_code)
