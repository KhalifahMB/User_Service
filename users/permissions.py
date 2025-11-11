# users/permissions.py
from rest_framework import permissions

class IsServiceOrOwner(permissions.BasePermission):
    """
    Allow access if request.user is staff (service) or owner of the resource.
    """
    def has_object_permission(self, request, view, obj):
        # obj may be a User instance
        if request.user and request.user.is_staff:
            return True
        return getattr(obj, "id", None) == getattr(request.user, "id", None)
