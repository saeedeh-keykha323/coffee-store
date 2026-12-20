"""Domain task entry points; stable Celery names for queued messages."""

from .reservations import release_expired_safe_reservations
