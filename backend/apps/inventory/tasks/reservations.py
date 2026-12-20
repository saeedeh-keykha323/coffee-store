from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.inventory.models import Reservation
from apps.inventory.services.stock import release_order_reservations
from apps.orders.models import Order
from apps.orders.services.lifecycle import transition_order
from apps.payments.models import PaymentAttempt, PaymentException
from apps.payments.services.state import transition_payment_attempt
from common.domain_rules import can_release_inventory


@shared_task(
    name="apps.inventory.tasks.release_expired_safe_reservations",
    bind=True,
    max_retries=5,
    default_retry_delay=60,
)
def release_expired_safe_reservations(self):
    """Expire overdue orders only after both timers and payment safety checks.

    The order row is the serialization point shared with checkout/payment
    initiation. Non-terminal attempts become reconciliation work at the normal
    payment deadline. A negative terminal outcome may release stock only after
    the separate 15-minute reservation expiry has also elapsed.
    """
    now = timezone.now()
    order_ids = Order.objects.filter(
        status=Order.Status.PENDING,
        payment_deadline__lte=now,
    ).values_list("pk", flat=True)
    expired = 0
    held = 0

    for order_id in order_ids.iterator():
        with transaction.atomic():
            order = (
                Order.objects.select_for_update()
                .filter(
                    pk=order_id,
                    status=Order.Status.PENDING,
                    payment_deadline__lte=timezone.now(),
                )
                .first()
            )
            if order is None:
                continue

            attempts = list(order.payment_attempts.select_for_update().order_by("pk"))
            reconciliation_due = False
            active_states = {
                PaymentAttempt.Status.CREATED,
                PaymentAttempt.Status.INITIATION_PENDING,
                PaymentAttempt.Status.AWAITING,
                PaymentAttempt.Status.VERIFYING,
            }
            for index, attempt in enumerate(attempts):
                if attempt.status in active_states:
                    attempt = transition_payment_attempt(
                        attempt=attempt,
                        new_status=PaymentAttempt.Status.RECONCILE,
                        reason="Payment deadline elapsed with an unresolved attempt.",
                    )
                    attempt.reconciliation_started_at = (
                        attempt.reconciliation_started_at or now
                    )
                    attempt.next_reconciliation_at = now
                    attempt.save(
                        update_fields=[
                            "reconciliation_started_at",
                            "next_reconciliation_at",
                        ]
                    )
                    attempts[index] = attempt
                    reconciliation_due = True
                elif (
                    attempt.status == PaymentAttempt.Status.RECONCILE
                    and attempt.next_reconciliation_at is None
                ):
                    attempt.reconciliation_started_at = (
                        attempt.reconciliation_started_at or now
                    )
                    attempt.next_reconciliation_at = now
                    attempt.save(
                        update_fields=[
                            "reconciliation_started_at",
                            "next_reconciliation_at",
                        ]
                    )
                    attempts[index] = attempt
                    reconciliation_due = True

            payment_states = [attempt.status for attempt in attempts]
            if can_release_inventory(payment_states):
                latest_active_expiry = (
                    order.reservations.filter(
                        state__in=[
                            Reservation.State.ACTIVE,
                            Reservation.State.RECONCILIATION,
                        ],
                    )
                    .order_by("-expires_at")
                    .values_list("expires_at", flat=True)
                    .first()
                )
                if latest_active_expiry and latest_active_expiry > now:
                    # The payment deadline and reservation expiry are separate
                    # approved timers. Do not release even a verified-negative
                    # order before its reservation window ends.
                    continue
                release_order_reservations(
                    order,
                    "Payment deadline and reservation window elapsed with no unresolved or successful payment.",
                )
                transition_order(
                    order=order,
                    new_status=Order.Status.EXPIRED,
                    reason="Payment deadline and reservation window elapsed; all payment attempts were terminal negative.",
                    actor=None,
                )
                expired += 1
            else:
                changed = Reservation.objects.filter(
                    order=order,
                    state=Reservation.State.ACTIVE,
                ).update(state=Reservation.State.RECONCILIATION)
                held += changed
                if reconciliation_due:
                    from apps.payments.services.reconciliation import (
                        enqueue_reconciliation_safely,
                    )

                    transaction.on_commit(enqueue_reconciliation_safely)
                if any(
                    state == PaymentAttempt.Status.SUCCEEDED for state in payment_states
                ):
                    succeeded = next(
                        attempt
                        for attempt in attempts
                        if attempt.status == PaymentAttempt.Status.SUCCEEDED
                    )
                    PaymentException.objects.get_or_create(
                        attempt=succeeded,
                        defaults={
                            "kind": "paid_pending_order",
                            "description": "A payment attempt is successful while the order remains Pending Payment. Inventory is held for administrator review.",
                        },
                    )
    return {
        "expired_orders": expired,
        "reservations_held_for_reconciliation": held,
    }
