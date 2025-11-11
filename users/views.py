# users/views.py
import logging
import os
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from django.conf import settings
from django .http import StreamingHttpResponse
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.views import TokenObtainPairView
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .serializers import (
    RegisterSerializer, UserSerializer,
)
from rest_framework.views import APIView
from .services.cache_service import (
    get_user_cached, set_user_cached, invalidate_user_cache,
)
# from .permissions import IsServiceOrOwner

logger = logging.getLogger(__name__)
User = get_user_model()

def wrapped_response(success, data=None, error=None, message="", meta=None, status_code=200):
    return Response({
        "success": success,
        "data": data,
        "error": error,
        "message": message,
        "meta": meta
    }, status=status_code)

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    @swagger_auto_schema(
        operation_summary="Register a new user",
        operation_description="Creates a new user and returns the user data with default notification preferences.",
        request_body=RegisterSerializer,
        responses={
            201: openapi.Response("User registered successfully", UserSerializer),
            400: "Validation error (invalid email, weak password, missing fields)"
        },
        tags=["Authentication"],
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception as e:
            # Log validation errors for diagnostics, preserve original behavior by re-raising
            logger.warning("Registration validation failed for data=%s", {k: v for k, v in request.data.items() if k.lower() not in ('password',)}, exc_info=True)
            raise
            return wrapped_response(False, data=None, error="User Registration Failed", message=str(e.message), status_code=status.HTTP_400_BAD_REQUEST)
        user = serializer.save()
        data = UserSerializer(user).data
        try:
            set_user_cached(str(user.id), data)
        except Exception:
            logger.exception("Failed to set cache for newly registered user %s", getattr(user, 'id', None))
        else:
            logger.info("Set cache for newly registered user %s", getattr(user, 'id', None))
        return wrapped_response(True, data=data, message="User registered", status_code=status.HTTP_201_CREATED)

class LoginTokenView(TokenObtainPairView):
    permission_classes = [permissions.AllowAny]
    # uses default serializer from simplejwt; response will be standard JWT pair
    
    @swagger_auto_schema(
        operation_summary="Obtain JWT token pair",
        operation_description="Authenticate with email and password to obtain access and refresh JWT tokens.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'email': openapi.Schema(type=openapi.TYPE_STRING, description='User email address'),
                'password': openapi.Schema(type=openapi.TYPE_STRING, description='User password'),
            },
            required=['email', 'password']
        ),
        responses={
            200: openapi.Response("JWT token pair issued"),
            401: "Invalid credentials"
        },
        tags=["Authentication"],
    )
    def post(self, request, *args, **kwargs):
        # Log login attempts (do not log passwords)
        user_field = request.data.get('username') or request.data.get('email') or request.data.get('user')
        logger.info("Login token requested for identifier present=%s", bool(user_field))
        try:
            response = super().post(request, *args, **kwargs)
        except Exception:
            logger.exception("Login token generation failed for identifier present=%s", bool(user_field))
            raise
        # successful issuance
        logger.info("Login token issued (status=%s) for identifier present=%s", response.status_code, bool(user_field))
        return response

class UserDetailView(generics.RetrieveAPIView):
    serializer_class = UserSerializer
    # permission_classes = [permissions.IsAuthenticated]
    lookup_field = "id"
    queryset = User.objects.all()

    @swagger_auto_schema(
        operation_summary="Retrieve user by ID",
        operation_description="Fetch a user's details by their UUID. Results are cached for 5 minutes. Falls back to database if cache is unavailable.",
        manual_parameters=[
            openapi.Parameter('id', openapi.IN_PATH, description="User UUID", type=openapi.TYPE_STRING)
        ],
        responses={
            200: openapi.Response("User details retrieved", UserSerializer),
            404: "User not found"
        },
        tags=["Users"],
    )
    def retrieve(self, request, *args, **kwargs):
        user_id = kwargs.get("id")
        # Use cache first
        try:
            cached = get_user_cached(str(user_id))
            if cached:
                logger.info("Cache hit for user %s", user_id)
                return wrapped_response(True, data=cached, message="User fetched (cache)")
            else:
                logger.info("Cache miss for user %s", user_id)
        except Exception:
            # If cache lookup fails, log and continue to fetch from DB
            logger.exception("Failed to get user cache for %s", user_id)
            cached = None
        user = get_object_or_404(User, id=user_id)
        logger.info("Fetched user %s from DB", user_id)
        data = UserSerializer(user).data
        try:
            set_user_cached(str(user_id), data)
        except Exception:
            logger.exception("Failed to set user cache for %s", user_id)
        else:
            logger.info("Set cache for user %s", user_id)
        return wrapped_response(True, data=data, message="User fetched")

class UpdateUserView(generics.UpdateAPIView):
    serializer_class = UserSerializer
    # permission_classes = [permissions.IsAuthenticated, IsServiceOrOwner]
    lookup_field = "id"
    queryset = User.objects.all()

    @swagger_auto_schema(
        operation_summary="Update user details",
        operation_description="Update user's name, push token, and/or notification preferences. At least one field must be provided. Cache is invalidated on successful update.",
        manual_parameters=[
            openapi.Parameter('id', openapi.IN_PATH, description="User UUID", type=openapi.TYPE_STRING)
        ],
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'name': openapi.Schema(type=openapi.TYPE_STRING, description='Full name'),
                'push_token': openapi.Schema(type=openapi.TYPE_STRING, description='Push notification token'),
                'preferences': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'email': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Enable email notifications'),
                        'push': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Enable push notifications'),
                        'language': openapi.Schema(type=openapi.TYPE_STRING, description='Preferred language code'),
                    },
                    description='Notification preferences'
                ),
            },
        ),
        responses={
            200: openapi.Response("User updated successfully", UserSerializer),
            400: "No updatable fields provided",
            404: "User not found"
        },
        tags=["Users"],
    )
    def update(self, request, *args, **kwargs):
        user = self.get_object()
        
        data = request.data
        changed = False
        name = data.get("name")
        push_token = data.get("push_token")
        prefs = data.get("preferences")

        if name is not None:
            user.name = name
            changed = True
        if push_token is not None:
            user.push_token = push_token or ""
            changed = True

        if changed:
            user.save()

        if prefs is not None:
            pref, _ = NotificationPreference.objects.get_or_create(user=user)
            email_val = prefs.get("email")
            push_val = prefs.get("push")
            language = prefs.get("language")
            if email_val is not None:
                pref.email = email_val
            if push_val is not None:
                pref.push = push_val
            pref.save()
            # Log preference changes
            changed_prefs = {k: v for k, v in (prefs.items() if isinstance(prefs, dict) else {})}
            logger.info("Updated notification preferences for user %s: %s", user.id, changed_prefs)

        if not changed and prefs is None:
            logger.info("No updatable fields provided for user %s", user.id)
            return wrapped_response(False, data=None, error="validation_error", message="No updatable fields provided", status_code=status.HTTP_400_BAD_REQUEST)

        try:
            invalidate_user_cache(str(user.id))
        except Exception:
            logger.exception("Failed to invalidate cache for user %s", user.id)
        else:
            logger.info("Invalidated cache for user %s", user.id)

        return wrapped_response(True, data=UserSerializer(user).data, message="User updated")

class LogFileView(APIView):
    """
    Simple view to read and display log files
    """
    
    def get(self, request, filename="user_service.log"):
        # Define logs directory path 
        log_dir = settings.LOG_DIR
        

        # Construct full file path
        file_path = os.path.join(log_dir, filename)

        # Check if file exists and is a .log file
        if not os.path.exists(file_path) or not filename.endswith('.log'):
            return Response(
                {'error': 'Log file not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            # Read log file content
            def file_iterator(file_path):
                with open(file_path, 'r', encoding='utf-8') as file:
                    for line in file:
                        yield line

            return StreamingHttpResponse(file_iterator(file_path), content_type='text/plain')
        except Exception as e:
            return Response(
                {'error': f'Error reading file: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )



