# users/services/cache_service.py
from django.core.cache import cache
import json
import logging

logger = logging.getLogger(__name__)

USER_CACHE_TTL = 300  # seconds (5 minutes)


def user_cache_key(user_id):
    return f"user:{user_id}:public"


def get_user_cached(user_id):
    """Return cached user data or None.

    This function is resilient to Redis connection/auth errors and will
    return None if the cache cannot be used so callers fall back to DB.
    """
    key = user_cache_key(user_id)
    try:
        logger.debug("Fetching user from cache, key=%s", key)
        data = cache.get(key)
        logger.debug("Cache returned for key=%s: %s", key, bool(data))
    except Exception as e:
        # catch Redis auth/connection errors and log a helpful message
        msg = str(e)
        logger.warning("Cache get failed for key=%s: %s", key, msg)
        # Provide actionable hint when auth is the cause
        if "invalid username-password pair" in msg.lower() or "authentication" in msg.lower():
            logger.error(
                "Redis authentication failed. Check REDIS_URL/credentials in settings and environment variables.\n"
                "Example URL when only password is used: redis://:password@host:6379/1\n"
                "If Redis 6+ uses ACL username, include it like: redis://username:password@host:6379/1"
            )
        return None
    return data if data else None


def set_user_cached(user_id, data):
    key = user_cache_key(user_id)
    try:
        cache.set(key, data, USER_CACHE_TTL)
    except Exception as e:
        logger.warning("Cache set failed for key=%s: %s", key, str(e))
        # swallow errors to avoid breaking primary request flow


def invalidate_user_cache(user_id):
    try:
        cache.delete(user_cache_key(user_id))
    except Exception as e:
        logger.warning("Cache delete failed for user %s: %s", user_id, str(e))

