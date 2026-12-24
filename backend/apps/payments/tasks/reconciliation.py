import logging
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.payments.models import PaymentAttempt, PaymentException
from apps.payments.services.gateway import lookup_payment
from apps.payments.services.payments import apply_verified_result
from common.domain_rules import PAYMENT_RECONCILIATION_DELAYS_MINUTES

logger = logging.getLogger(__name__)


@shared_task(
    name="apps.payments.tasks.reconcile_unknown_payments",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def reconcile_unknown_payments(self):
    now = timezone.now()
    due_ids = list(
        PaymentAttempt.objects.filter(
            status=PaymentAttempt.Status.RECONCILE,
            next_reconciliation_at__lte=now,
        ).values_list("pk", flat=True)
    )
    processed = 0

    for attempt_id in due_ids:
        # Claim the due check under a row lock and advance the check number
        # before external I/O. If a worker crashes after lookup, the next lease
        # uses a new event key and re-queries rather than suppressing a changed
        # provider result as a duplicate of the previous attempt.
        with transaction.atomic():
            attempt = (
                PaymentAttempt.objects.select_for_update().filter(pk=attempt_id).first()
            )
            if (
                not attempt
                or attempt.status != PaymentAttempt.Status.RECONCILE
                or not attempt.next_reconciliation_at
                or attempt.next_reconciliation_at > now
            ):
                continue
            check_number = attempt.reconciliation_checks + 1
            attempt.reconciliation_checks = check_number
            attempt.reconciliation_started_at = attempt.reconciliation_started_at or now
            attempt.next_reconciliation_at = now + timedelta(minutes=1)
            attempt.save(
                update_fields=[
                    "reconciliation_checks",
                    "reconciliation_started_at",
                    "next_reconciliation_at",
                ]
            )
            attempt_snapshot = attempt

        try:
            result = lookup_payment(attempt_snapshot)
        except Exception:
            # Never log provider payloads or credentials; unknown results remain held.
            logger.warning(
                "Payment provider lookup failed for attempt_id=%s", attempt_id
            )
            result = "unknown"

        apply_verified_result(
            attempt_id=attempt_id,
            event_key=f"reconcile-{attempt_id}-{check_number}",
            reference=attempt_snapshot.gateway_reference,
            result=result,
            payload={
                "source": "reconciliation",
                "check": check_number,
                "result": result,
                "reference": attempt_snapshot.gateway_reference,
            },
        )

        with transaction.atomic():
            locked = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
            if locked.status != PaymentAttempt.Status.RECONCILE:
                processed += 1
                continue
            current = timezone.now()
            elapsed = current - (locked.reconciliation_started_at or current)
            if elapsed >= timedelta(hours=24):
                locked.next_reconciliation_at = None
                PaymentException.objects.get_or_create(
                    attempt=locked,
                    defaults={
                        "kind": "reconciliation_timeout",
                        "description": "Payment outcome remains unknown after 24 hours; administrator escalation required.",
                    },
                )
            else:
                # First lookup is immediate, then +1, +5, +15, and every 30m.
                delay_index = min(
                    check_number,
                    len(PAYMENT_RECONCILIATION_DELAYS_MINUTES) - 1,
                )
                delay = PAYMENT_RECONCILIATION_DELAYS_MINUTES[delay_index]
                locked.next_reconciliation_at = current + timedelta(minutes=delay)
            locked.save(update_fields=["next_reconciliation_at"])
        processed += 1
    return processed
