# users/serializers.py
from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import NotificationPreference

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    preference = serializers.SerializerMethodField()

    def get_preference(self, obj):
        pref = getattr(obj, "preference", None)
        if not pref:
            return None
        return PreferenceSerializer(pref).data
    class Meta:
        model = User
        fields = ("id", "email", "name", "push_token", "created_at", "updated_at", "preference")
        read_only_fields = ("id", "created_at", "updated_at")

class PreferenceSerializer(serializers.ModelSerializer):
    email = serializers.BooleanField()
    push = serializers.BooleanField()

    class Meta:
        model = NotificationPreference
        fields = ("email", "push", "updated_at")
        read_only_fields = ("updated_at",)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    name = serializers.CharField()
    push_token = serializers.CharField(write_only=True, required=False, allow_blank=True)
    preferences = PreferenceSerializer(required=False)

    class Meta:
        model = User
        fields = ("email", "name", "push_token", "preferences", "password")

    def create(self, validated_data):
        prefs_data = validated_data.pop('preferences', None)
        push_token = validated_data.pop('push_token', "")
        # Ensure push_token is passed to create_user and create preferences with the user set
        user = User.objects.create_user(push_token=push_token, **validated_data)
        if prefs_data:
            # Update existing preferences (created by create_user) with user's chosen values
            preference = user.preference
            for key, value in prefs_data.items():
                setattr(preference, key, value)
            preference.save()
        return user
    
    def to_representation(self, instance):
        """Include preferences in response output."""
        data = super().to_representation(instance)
        preference = getattr(instance, "preference", None)
        data["preferences"] = (
            PreferenceSerializer(preference).data if preference else None
        )
        return data

class UpdatePushTokenSerializer(serializers.Serializer):
    push_token = serializers.CharField(allow_blank=True, required=True)


