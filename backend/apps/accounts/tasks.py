import secrets
from datetime import timedelta

from celery import shared_task
from django.db import transaction, models
from django.utils import timezone

from apps.accounts.models import OTPChallenge
from apps.accounts.services.otp import _digest, sms_adapter


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def send_otp_sms(self, challenge_id):
    """Generate and deliver an OTP without putting plaintext in Redis or logs.

    The challenge row remains locked during the provider call. A concurrent
    resend therefore cannot supersede the challenge between the final validity
    check and the actual delivery.
    """
    try:
        with transaction.atomic():
            challenge = OTPChallenge.objects.select_for_update().filter(pk=challenge_id).first()
            if not challenge or not challenge.is_valid:
                return
            code = f"{secrets.randbelow(1_000_000):06d}"
            challenge.code_hash = _digest(code)
            challenge.expires_at = timezone.now() + timedelta(minutes=2)
            challenge.save(update_fields=["code_hash", "expires_at"])
            sms_adapter().send(challenge.mobile, code)
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            OTPChallenge.objects.filter(
                pk=challenge_id, consumed_at__isnull=True,
            ).update(consumed_at=timezone.now())
            raise
        raise self.retry(exc=exc)


@shared_task
def cleanup_expired_auth_artifacts():
    """Purge expired temporary grants and OTP records after audit retention."""
    from apps.accounts.models import RecoveryGrant

    now = timezone.now()
    otp_cutoff = now - timedelta(days=365)
    grant_cutoff = now - timedelta(days=30)
    challenges_deleted, _ = OTPChallenge.objects.filter(
        created_at__lt=otp_cutoff,
    ).filter(
        models.Q(consumed_at__lt=otp_cutoff) | models.Q(expires_at__lt=otp_cutoff)
    ).delete()
    grants_deleted, _ = RecoveryGrant.objects.filter(
        created_at__lt=grant_cutoff,
    ).filter(
        models.Q(consumed_at__lt=grant_cutoff) | models.Q(expires_at__lt=grant_cutoff)
    ).delete()
    return {"otp_challenges_deleted": challenges_deleted, "recovery_grants_deleted": grants_deleted}
