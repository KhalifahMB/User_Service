# users/urls.py
from django.urls import path
from .views import (
  RegisterView, UserDetailView, UpdateUserView, LogFileView
  # LoginTokenView
)
# from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

app_name = "users"
 
urlpatterns = [
  # path("login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
  # path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

  path("users/", RegisterView.as_view(), name="register"),
  path("users/<uuid:id>/", UserDetailView.as_view(), name="user_detail"),
  path("users/<uuid:id>/update/", UpdateUserView.as_view(), name="user_update"),
  path('logs/', LogFileView.as_view(), name='log-list')
]
