from django.db import transaction

from apps.orders.models import Order
from apps.payments.models import PaymentAttempt, PaymentAttemptStatusHistory


class InvalidPaymentTransition(Exception):
    pass


PAYMENT_TRANSITIONS = {
    PaymentAttempt.Status.CREATED: {
        PaymentAttempt.Status.INITIATION_PENDING,
        PaymentAttempt.Status.FAILED,
        PaymentAttempt.Status.RECONCILE,
    },
    PaymentAttempt.Status.INITIATION_PENDING: {
        PaymentAttempt.Status.AWAITING,
        PaymentAttempt.Status.FAILED,
        PaymentAttempt.Status.RECONCILE,
        PaymentAttempt.Status.SUCCEEDED,
    },
    PaymentAttempt.Status.AWAITING: {
        PaymentAttempt.Status.VERIFYING,
        PaymentAttempt.Status.SUCCEEDED,
        PaymentAttempt.Status.FAILED,
        PaymentAttempt.Status.EXPIRED,
        PaymentAttempt.Status.RECONCILE,
    },
    PaymentAttempt.Status.VERIFYING: {
        PaymentAttempt.Status.SUCCEEDED,
        PaymentAttempt.Status.FAILED,
        PaymentAttempt.Status.EXPIRED,
        PaymentAttempt.Status.RECONCILE,
    },
    PaymentAttempt.Status.RECONCILE: {
        PaymentAttempt.Status.SUCCEEDED,
        PaymentAttempt.Status.FAILED,
        PaymentAttempt.Status.EXPIRED,
    },
    PaymentAttempt.Status.SUCCEEDED: set(),
    PaymentAttempt.Status.FAILED: set(),
    PaymentAttempt.Status.EXPIRED: set(),
}


@transaction.atomic
def transition_payment_attempt(
    *,
    attempt,
    new_status,
    reason,
    actor=None,
    allow_terminal_override=False,
):
    if not reason or not reason.strip():
        raise InvalidPaymentTransition("A payment transition reason is required.")

    # Keep the global lock order consistent with callbacks and reservation
    # expiry: Order -> PaymentAttempt -> audit row.
    order_id = PaymentAttempt.objects.values_list("order_id", flat=True).get(
        pk=attempt.pk
    )
    order = Order.objects.select_for_update().get(pk=order_id)
    locked = PaymentAttempt.objects.select_for_update().get(
        pk=attempt.pk, order_id=order.pk
    )
    previous = locked.status
    if previous == new_status:
        return locked

    allowed = new_status in PAYMENT_TRANSITIONS.get(previous, set())
    terminal_override = (
        allow_terminal_override
        and previous in {PaymentAttempt.Status.FAILED, PaymentAttempt.Status.EXPIRED}
        and new_status == PaymentAttempt.Status.SUCCEEDED
    )
    if not allowed and not terminal_override:
        raise InvalidPaymentTransition(
            f"Payment transition {previous} -> {new_status} is not allowed."
        )

    locked.status = new_status
    locked.save(update_fields=["status"])
    PaymentAttemptStatusHistory.objects.create(
        attempt=locked,
        previous_status=previous,
        new_status=new_status,
        reason=reason.strip()[:255],
        actor=actor,
    )
    return locked
