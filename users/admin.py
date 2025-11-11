from django.contrib import admin
from .models import User, NotificationPreference

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "name", "created_at", "preference")
    search_fields = ("email",)

@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "email", "push", "updated_at")
