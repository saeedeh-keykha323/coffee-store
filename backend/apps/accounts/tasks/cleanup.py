import secrets
from datetime import timedelta

from celery import shared_task
from django.db import models, transaction
from django.utils import timezone

from apps.accounts.models import OTPChallenge
from apps.accounts.services.otp import _digest, sms_adapter


@shared_task(name="apps.accounts.tasks.cleanup_expired_auth_artifacts")
def cleanup_expired_auth_artifacts():
    """Purge expired temporary grants and OTP records after audit retention."""
    from apps.accounts.models import RecoveryGrant

    now = timezone.now()
    otp_cutoff = now - timedelta(days=365)
    grant_cutoff = now - timedelta(days=30)
    challenges_deleted, _ = (
        OTPChallenge.objects.filter(
            created_at__lt=otp_cutoff,
        )
        .filter(
            models.Q(consumed_at__lt=otp_cutoff) | models.Q(expires_at__lt=otp_cutoff)
        )
        .delete()
    )
    grants_deleted, _ = (
        RecoveryGrant.objects.filter(
            created_at__lt=grant_cutoff,
        )
        .filter(
            models.Q(consumed_at__lt=grant_cutoff)
            | models.Q(expires_at__lt=grant_cutoff)
        )
        .delete()
    )
    return {
        "otp_challenges_deleted": challenges_deleted,
        "recovery_grants_deleted": grants_deleted,
    }
