import hashlib
import json

from django.db import transaction
from django.utils import timezone

from apps.inventory.models import Reservation
from apps.inventory.services.stock import (
    commit_order_reservations,
    release_order_reservations,
    reservation_window_elapsed,
)
from apps.orders.models import Order, OrderStatusHistory
from apps.orders.services.lifecycle import cancel_paid_order, transition_order
from apps.payments.models import PaymentAttempt, PaymentEvent, PaymentException
from apps.payments.services.state import transition_payment_attempt
from common.domain_rules import can_release_inventory


class PaymentResolutionError(Exception):
    pass


@transaction.atomic
def resolve_payment_exception(
    *,
    exception_id,
    outcome,
    reason,
    actor,
    evidence_reference="",
    refund_reference="",
    refund_confirmed=False,
):
    """Resolve an unknown/late payment only after independent administrator verification.

    Outcomes: `fulfill` (provider confirms charge and held stock is available),
    `not_paid` (provider confirms no charge), or `refunded` (external refund is
    completed). Expired/cancelled orders are never reactivated.
    """
    if not reason or not reason.strip():
        raise PaymentResolutionError("A resolution reason is required.")
    # Match the global order -> attempt -> exception lock order used by payment
    # callbacks and reservation expiry to prevent cross-workflow deadlocks.
    exception_snapshot = PaymentException.objects.select_related("attempt").get(
        pk=exception_id
    )
    attempt_id = exception_snapshot.attempt_id
    order_id = PaymentAttempt.objects.values_list("order_id", flat=True).get(
        pk=attempt_id
    )
    order = Order.objects.select_for_update().get(pk=order_id)
    attempt = PaymentAttempt.objects.select_for_update().get(
        pk=attempt_id, order_id=order.pk
    )
    exception = PaymentException.objects.select_for_update().get(
        pk=exception_id, attempt_id=attempt.pk
    )
    if exception.resolved_at:
        raise PaymentResolutionError(
            "This payment exception has already been resolved."
        )
    now = timezone.now()

    if outcome in {"fulfill", "not_paid", "refunded"}:
        if not evidence_reference or not evidence_reference.strip():
            raise PaymentResolutionError(
                "A provider evidence/reference value is required."
            )
    else:
        raise PaymentResolutionError("Unsupported resolution outcome.")

    if outcome == "fulfill":
        if order.status != Order.Status.PENDING:
            raise PaymentResolutionError(
                "Expired and cancelled orders cannot be reactivated."
            )
        if evidence_reference.strip() != attempt.gateway_reference:
            raise PaymentResolutionError(
                "Evidence reference does not match the payment attempt."
            )
        held = list(
            Reservation.objects.select_for_update()
            .filter(
                order=order,
                state__in=[Reservation.State.ACTIVE, Reservation.State.RECONCILIATION],
            )
            .select_related("stock__variant")
            .order_by("stock_id", "pk")
        )
        expected = {item.variant_id: item.quantity for item in order.items.all()}
        actual = {row.stock.variant_id: row.quantity for row in held}
        if not held or len(held) != len(expected) or actual != expected:
            raise PaymentResolutionError(
                "A complete inventory hold is not available for fulfillment."
            )
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status=PaymentAttempt.Status.SUCCEEDED,
            reason=f"Administrator verified payment and authorized fulfillment: {reason.strip()}",
            actor=actor,
            allow_terminal_override=True,
        )
        attempt.verified_at = attempt.verified_at or now
        attempt.save(update_fields=["verified_at"])
        commit_order_reservations(order)
        transition_order(
            order=order,
            new_status=Order.Status.PROCESSING,
            reason=f"Administrator independently verified and authorized late payment fulfillment: {reason.strip()}"[
                :255
            ],
            actor=actor,
        )
        resolution = f"Fulfillment manually authorized. Evidence: {evidence_reference.strip()}. {reason.strip()}"

    elif outcome == "not_paid":
        if attempt.status == PaymentAttempt.Status.SUCCEEDED:
            raise PaymentResolutionError(
                "A successful payment cannot be resolved as not paid."
            )
        if attempt.status not in {
            PaymentAttempt.Status.FAILED,
            PaymentAttempt.Status.EXPIRED,
        }:
            attempt = transition_payment_attempt(
                attempt=attempt,
                new_status=PaymentAttempt.Status.FAILED,
                reason=f"Administrator independently confirmed no payment: {reason.strip()}",
                actor=actor,
                allow_terminal_override=True,
            )
        states = list(order.payment_attempts.values_list("status", flat=True))
        if can_release_inventory(states) and reservation_window_elapsed(order, now=now):
            release_order_reservations(
                order,
                f"Administrator verified no payment using {evidence_reference.strip()}: {reason.strip()}",
            )
            if (
                order.status == Order.Status.PENDING
                and order.payment_deadline <= now
                and reservation_window_elapsed(order, now=now)
            ):
                transition_order(
                    order=order,
                    new_status=Order.Status.EXPIRED,
                    reason=f"Administrator verified no payment after deadline: {reason.strip()}"[
                        :255
                    ],
                    actor=actor,
                )
        resolution = f"Provider independently confirmed no charge. Evidence: {evidence_reference.strip()}. {reason.strip()}"

    else:  # refunded
        if not refund_reference or not refund_reference.strip() or not refund_confirmed:
            raise PaymentResolutionError(
                "External refund reference and confirmation are required."
            )
        other_attempts = order.payment_attempts.exclude(pk=attempt.pk)
        if other_attempts.filter(
            status__in=[
                PaymentAttempt.Status.CREATED,
                PaymentAttempt.Status.INITIATION_PENDING,
                PaymentAttempt.Status.AWAITING,
                PaymentAttempt.Status.VERIFYING,
                PaymentAttempt.Status.RECONCILE,
            ]
        ).exists():
            raise PaymentResolutionError(
                "Other payment attempts must be reconciled before releasing this order hold."
            )
        other_success_exists = other_attempts.filter(
            status=PaymentAttempt.Status.SUCCEEDED
        ).exists()
        if attempt.status != PaymentAttempt.Status.SUCCEEDED:
            attempt = transition_payment_attempt(
                attempt=attempt,
                new_status=PaymentAttempt.Status.SUCCEEDED,
                reason=f"Administrator confirmed external refund: {reason.strip()}",
                actor=actor,
                allow_terminal_override=True,
            )
            attempt.verified_at = attempt.verified_at or now
            attempt.save(update_fields=["verified_at"])
        if not other_success_exists and order.status == Order.Status.PROCESSING:
            cancel_paid_order(
                order=order,
                reason=reason,
                refund_reference=refund_reference,
                refund_confirmed=True,
                stock_restorable=False,
                actor=actor,
            )
        elif not other_success_exists and order.status in [
            Order.Status.PENDING,
            Order.Status.EXPIRED,
            Order.Status.CANCELLED,
        ]:
            if not reservation_window_elapsed(order, now=now):
                raise PaymentResolutionError(
                    "The 15-minute reservation window must elapse before the refunded order hold can be released."
                )
            release_order_reservations(
                order,
                f"Administrator confirmed external refund {refund_reference.strip()}: {reason.strip()}",
                allow_verified_payment=True,
            )
            if order.status == Order.Status.PENDING:
                previous = order.status
                order.status = Order.Status.CANCELLED
                order.cancellation_reason = reason.strip()
                order.manual_refund_reference = refund_reference.strip()
                order.manual_refund_confirmed_at = now
                order.save(
                    update_fields=[
                        "status",
                        "cancellation_reason",
                        "manual_refund_reference",
                        "manual_refund_confirmed_at",
                        "updated_at",
                    ]
                )
                OrderStatusHistory.objects.create(
                    order=order,
                    previous_status=previous,
                    new_status=Order.Status.CANCELLED,
                    actor=actor,
                    reason=f"Late payment externally refunded: {reason.strip()}"[:255],
                )
        # If another attempt already paid, this refund resolves only the duplicate
        # charge. Shipped/delivered orders are never stock-restored by this workflow.
        resolution = f"External refund confirmed: {refund_reference.strip()}. Evidence: {evidence_reference.strip()}. {reason.strip()}"

    digest = hashlib.sha256(
        json.dumps(
            {
                "outcome": outcome,
                "reason": reason,
                "evidence_reference": evidence_reference,
                "refund_reference": refund_reference,
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    PaymentEvent.objects.get_or_create(
        event_key=f"admin-resolution-{exception.pk}",
        defaults={
            "attempt": attempt,
            "event_type": "administrator_resolution",
            "payload_digest": digest,
        },
    )
    exception.resolved_at = now
    exception.resolution = resolution
    exception.resolved_by = actor
    exception.save(update_fields=["resolved_at", "resolution", "resolved_by"])
    return exception
