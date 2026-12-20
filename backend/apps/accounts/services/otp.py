import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
from django.utils import timezone
from django.utils.module_loading import import_string

from apps.accounts.models import OTPChallenge
from common.domain_rules import normalize_digits


class OTPUnavailable(Exception):
    pass


class ConsoleSMSAdapter:
    def send(self, mobile, code):
        if not settings.DEBUG:
            raise ImproperlyConfigured("Console SMS adapter is development-only.")
        # The local UI receives a DEBUG-only development_otp field. Never log
        # the OTP value or send it to a persistent broker in console mode.
        return None


class DisabledSMSAdapter:
    def send(self, mobile, code):
        raise OTPUnavailable("SMS provider is not configured.")


def sms_adapter():
    adapter_path = getattr(settings, "SMS_ADAPTER_CLASS", "")
    if adapter_path:
        return import_string(adapter_path)()
    if settings.SMS_ADAPTER == "console" and settings.DEBUG:
        return ConsoleSMSAdapter()
    return DisabledSMSAdapter()


def ensure_sms_available():
    try:
        adapter = sms_adapter()
    except Exception as exc:
        raise OTPUnavailable("SMS provider could not be initialized.") from exc
    if isinstance(adapter, DisabledSMSAdapter):
        raise OTPUnavailable("SMS provider is not configured.")
    return adapter


def _digest(code):
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        code.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()


@transaction.atomic
def issue_otp(mobile, purpose, source_ip=None):
    adapter = ensure_sms_available()
    # Serialize issuance for a mobile/purpose pair and source IP. Without a
    # per-key lock, simultaneous requests could bypass cooldown/rate limits or
    # leave two valid challenges. PostgreSQL advisory locks are transaction-scoped.
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                [mobile, purpose],
            )
            if source_ip:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                    [source_ip, "otp-issuance-ip"],
                )
    now = timezone.now()
    recent = OTPChallenge.objects.filter(
        mobile=mobile,
        purpose=purpose,
        created_at__gte=now - timedelta(hours=1),
    ).count()
    if (
        source_ip
        and OTPChallenge.objects.filter(
            source_ip=source_ip,
            created_at__gte=now - timedelta(hours=1),
        ).count()
        >= 10
    ):
        raise OTPUnavailable("IP issuance rate limit reached.")
    if OTPChallenge.objects.filter(
        mobile=mobile,
        purpose=purpose,
        locked_until__gt=now,
    ).exists():
        raise OTPUnavailable("OTP issuance locked for 15 minutes.")
    if recent >= 5:
        raise OTPUnavailable("Issuance rate limit reached.")

    last = (
        OTPChallenge.objects.filter(
            mobile=mobile,
            purpose=purpose,
        )
        .order_by("-created_at")
        .first()
    )
    if last and last.created_at > now - timedelta(seconds=60):
        raise OTPUnavailable("Resend cooldown active.")

    OTPChallenge.objects.filter(
        mobile=mobile,
        purpose=purpose,
        consumed_at__isnull=True,
    ).update(consumed_at=now)

    # The broker receives only a challenge identifier. A worker generates the
    # OTP immediately before delivery, stores only its HMAC, and keeps the
    # plaintext code in process memory for the provider call.
    challenge = OTPChallenge.objects.create(
        mobile=mobile,
        purpose=purpose,
        code_hash=_digest(secrets.token_hex(32)),
        expires_at=now + timedelta(minutes=2),
        source_ip=source_ip,
        created_at=now,
    )

    if isinstance(adapter, ConsoleSMSAdapter) and settings.DEBUG:
        code = f"{secrets.randbelow(1_000_000):06d}"
        challenge.code_hash = _digest(code)
        challenge.save(update_fields=["code_hash"])
        challenge._debug_code = code
        return challenge

    from apps.accounts.tasks import send_otp_sms

    def enqueue_delivery():
        try:
            send_otp_sms.apply_async(args=[challenge.pk], expires=120)
        except Exception as exc:
            OTPChallenge.objects.filter(
                pk=challenge.pk,
                consumed_at__isnull=True,
            ).update(consumed_at=timezone.now())
            raise OTPUnavailable("SMS delivery queue is unavailable.") from exc

    transaction.on_commit(enqueue_delivery)
    return challenge


@transaction.atomic
def verify_otp(challenge_id, code, purpose):
    challenge = OTPChallenge.objects.select_for_update().get(
        pk=challenge_id,
        purpose=purpose,
    )
    if not challenge.is_valid:
        return False

    challenge.attempts += 1
    normalized_code = normalize_digits(code)
    valid_format = (
        len(normalized_code) == 6
        and normalized_code.isascii()
        and normalized_code.isdigit()
    )
    ok = valid_format and hmac.compare_digest(
        challenge.code_hash, _digest(normalized_code)
    )
    if ok:
        challenge.consumed_at = timezone.now()
        challenge.verified_at = challenge.consumed_at
    elif challenge.attempts >= 5:
        challenge.consumed_at = timezone.now()
        challenge.locked_until = challenge.consumed_at + timedelta(minutes=15)
    challenge.save(
        update_fields=["attempts", "consumed_at", "verified_at", "locked_until"]
    )
    return ok
