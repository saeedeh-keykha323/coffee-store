import hashlib
import json
import logging

from django.db import transaction
from django.utils import timezone

from apps.inventory.models import Reservation
from apps.inventory.services.stock import (
    InsufficientStock,
    commit_order_reservations,
    release_order_reservations,
    reservation_window_elapsed,
    reserve_order_stock,
)
from apps.orders.models import Order
from apps.orders.services.lifecycle import transition_order
from apps.payments.models import (
    PaymentAttempt,
    PaymentAttemptStatusHistory,
    PaymentEvent,
)
from apps.payments.services.gateway import GatewayUnavailable, gateway
from apps.payments.services.state import transition_payment_attempt
from common.domain_rules import MAX_PAYMENT_ATTEMPTS

logger = logging.getLogger(__name__)


class PaymentRuleError(Exception):
    pass


@transaction.atomic
def _prepare_payment_attempt(*, order, user, idempotency_key):
    """Persist an initiation attempt before making an external network call."""
    order = Order.objects.select_for_update().get(pk=order.pk, user=user)
    existing = PaymentAttempt.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        if existing.order_id != order.pk:
            raise PaymentRuleError(
                "Idempotency key has already been used for another order."
            )
        return existing, False

    if order.status != Order.Status.PENDING:
        raise PaymentRuleError("Order is not payable.")
    if timezone.now() > order.payment_deadline:
        raise PaymentRuleError("Payment deadline has passed.")
    if order.payment_attempts.filter(status=PaymentAttempt.Status.RECONCILE).exists():
        raise PaymentRuleError(
            "Payment outcome is unresolved; reconciliation is required."
        )

    active_statuses = [
        PaymentAttempt.Status.CREATED,
        PaymentAttempt.Status.INITIATION_PENDING,
        PaymentAttempt.Status.AWAITING,
        PaymentAttempt.Status.VERIFYING,
    ]
    if order.payment_attempts.filter(status__in=active_statuses).exists():
        raise PaymentRuleError("A payment attempt is already active.")
    if order.payment_attempts.count() >= MAX_PAYMENT_ATTEMPTS:
        raise PaymentRuleError("Maximum payment attempts reached.")
    if order.reservations.filter(state=Reservation.State.COMMITTED).exists():
        raise PaymentRuleError(
            "Inventory for this order was already committed; payment initiation is blocked."
        )
    if not order.reservations.filter(state=Reservation.State.ACTIVE).exists():
        reserve_order_stock(order)

    attempt = PaymentAttempt.objects.create(
        order=order,
        attempt_number=order.payment_attempts.count() + 1,
        amount_rial=order.total_rial,
        idempotency_key=idempotency_key,
        status=PaymentAttempt.Status.CREATED,
    )
    PaymentAttemptStatusHistory.objects.create(
        attempt=attempt,
        previous_status="",
        new_status=PaymentAttempt.Status.CREATED,
        reason="Payment attempt created",
    )
    attempt = transition_payment_attempt(
        attempt=attempt,
        new_status=PaymentAttempt.Status.INITIATION_PENDING,
        reason="Payment initiation requested",
    )
    return attempt, True


@transaction.atomic
def _record_gateway_unavailable(*, attempt_id):
    """Record a known pre-initiation failure without releasing the order hold."""
    order_id = PaymentAttempt.objects.values_list("order_id", flat=True).get(
        pk=attempt_id
    )
    Order.objects.select_for_update().get(pk=order_id)
    attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
    if attempt.status == PaymentAttempt.Status.INITIATION_PENDING:
        transition_payment_attempt(
            attempt=attempt,
            new_status=PaymentAttempt.Status.FAILED,
            reason="Gateway confirmed initiation was unavailable before request dispatch.",
        )


@transaction.atomic
def _record_unknown_gateway_outcome(*, attempt_id, reference=""):
    """Keep a possibly initiated charge and its inventory hold for reconciliation."""
    order_id = PaymentAttempt.objects.values_list("order_id", flat=True).get(
        pk=attempt_id
    )
    order = Order.objects.select_for_update().get(pk=order_id)
    attempt = PaymentAttempt.objects.select_for_update().get(
        pk=attempt_id, order_id=order.pk
    )
    if reference:
        attempt.gateway_reference = reference
    if attempt.status in {
        PaymentAttempt.Status.CREATED,
        PaymentAttempt.Status.INITIATION_PENDING,
        PaymentAttempt.Status.AWAITING,
        PaymentAttempt.Status.VERIFYING,
        PaymentAttempt.Status.RECONCILE,
    }:
        if attempt.status != PaymentAttempt.Status.RECONCILE:
            attempt = transition_payment_attempt(
                attempt=attempt,
                new_status=PaymentAttempt.Status.RECONCILE,
                reason="Gateway initiation outcome is unknown; reconciliation required.",
            )
        attempt.gateway_reference = reference or attempt.gateway_reference
        attempt.reconciliation_started_at = (
            attempt.reconciliation_started_at or timezone.now()
        )
        attempt.next_reconciliation_at = timezone.now()
        attempt.save(
            update_fields=[
                "gateway_reference",
                "reconciliation_started_at",
                "next_reconciliation_at",
            ]
        )
        Reservation.objects.filter(
            order=order,
            state=Reservation.State.ACTIVE,
        ).update(state=Reservation.State.RECONCILIATION)
        from apps.payments.services.reconciliation import enqueue_reconciliation_safely

        transaction.on_commit(enqueue_reconciliation_safely)
    elif reference:
        attempt.save(update_fields=["gateway_reference"])
    return attempt


@transaction.atomic
def _record_gateway_initiation(*, attempt_id, reference, redirect_url):
    """Persist provider result without overwriting a concurrent callback result."""
    order_id = PaymentAttempt.objects.values_list("order_id", flat=True).get(
        pk=attempt_id
    )
    order = Order.objects.select_for_update().get(pk=order_id)
    attempt = PaymentAttempt.objects.select_for_update().get(
        pk=attempt_id, order_id=order.pk
    )
    attempt.gateway_reference = reference
    attempt.gateway_payload = {"redirect_url": redirect_url}

    if attempt.status == PaymentAttempt.Status.INITIATION_PENDING:
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status=PaymentAttempt.Status.AWAITING,
            reason="Gateway returned a customer payment URL.",
        )
        attempt.gateway_reference = reference
        attempt.gateway_payload = {"redirect_url": redirect_url}
        attempt.save(update_fields=["gateway_reference", "gateway_payload"])
        return attempt, redirect_url

    if attempt.status == PaymentAttempt.Status.RECONCILE:
        # A callback or expiry worker may have raced the provider response. Keep
        # the reconciliation state, but enrich the attempt with its reference.
        attempt.next_reconciliation_at = timezone.now()
        attempt.save(
            update_fields=[
                "gateway_reference",
                "gateway_payload",
                "next_reconciliation_at",
            ]
        )
        from apps.payments.services.reconciliation import enqueue_reconciliation_safely

        transaction.on_commit(enqueue_reconciliation_safely)
        return attempt, None

    attempt.save(update_fields=["gateway_reference", "gateway_payload"])
    if attempt.status == PaymentAttempt.Status.AWAITING:
        return attempt, redirect_url
    return attempt, None


def initiate_payment(*, order, user, idempotency_key):
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.strip()
        or len(idempotency_key) > 100
    ):
        raise PaymentRuleError("A valid payment idempotency key is required.")
    idempotency_key = idempotency_key.strip()

    attempt, should_initiate = _prepare_payment_attempt(
        order=order,
        user=user,
        idempotency_key=idempotency_key,
    )
    if not should_initiate:
        return attempt, attempt.gateway_payload.get("redirect_url")

    # Do not hold PostgreSQL row locks while waiting on the external gateway.
    # The durable INITIATION_PENDING record and provider idempotency key make a
    # timeout/crash recoverable through reconciliation.
    try:
        result = gateway().initiate(attempt)
    except GatewayUnavailable:
        _record_gateway_unavailable(attempt_id=attempt.pk)
        raise
    except Exception as exc:
        logger.warning(
            "Gateway initiation outcome is unknown for attempt_id=%s.", attempt.pk
        )
        return _record_unknown_gateway_outcome(
            attempt_id=attempt.pk,
            reference=getattr(exc, "reference", ""),
        ), None

    return _record_gateway_initiation(
        attempt_id=attempt.pk,
        reference=result.reference,
        redirect_url=result.redirect_url,
    )


@transaction.atomic
def apply_verified_result(*, attempt_id, event_key, reference, result, payload):
    # Lock order before attempt everywhere (expiry, initiation and admin
    # resolution use the same order -> attempt lock order) to avoid deadlocks.
    order_id = PaymentAttempt.objects.values_list("order_id", flat=True).get(
        pk=attempt_id
    )
    order = Order.objects.select_for_update().get(pk=order_id)
    attempt = PaymentAttempt.objects.select_for_update().get(
        pk=attempt_id, order_id=order.pk
    )
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()
    event, created = PaymentEvent.objects.get_or_create(
        event_key=event_key,
        defaults={
            "attempt": attempt,
            "event_type": "gateway_result",
            "payload_digest": digest,
        },
    )
    if not created:
        if event.attempt_id != attempt.pk or event.payload_digest != digest:
            raise PaymentRuleError(
                "Callback event identifier collision or payload mismatch."
            )
        return attempt

    if attempt.status in [
        PaymentAttempt.Status.SUCCEEDED,
        PaymentAttempt.Status.FAILED,
        PaymentAttempt.Status.EXPIRED,
    ]:
        if attempt.status == PaymentAttempt.Status.SUCCEEDED or result == "failure":
            return attempt
        from apps.payments.models import PaymentException

        PaymentException.objects.get_or_create(
            attempt=attempt,
            defaults={
                "kind": "conflicting_terminal_result",
                "description": "A conflicting gateway result arrived after a terminal payment state. Manual administrator review is required.",
            },
        )
        return attempt

    if reference != attempt.gateway_reference:
        result = "unknown"

    if result == "success" and reference == attempt.gateway_reference:
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status=PaymentAttempt.Status.SUCCEEDED,
            reason="Gateway server-side verification confirmed payment success.",
        )
        attempt.verified_at = timezone.now()
        attempt.save(update_fields=["verified_at"])
        if (
            order.status == Order.Status.PENDING
            and timezone.now() <= order.payment_deadline
        ):
            try:
                commit_order_reservations(order)
            except InsufficientStock:
                # A verified charge must be retained even if reservation data is
                # inconsistent. Hold surviving reservations and escalate.
                Reservation.objects.filter(
                    order=order,
                    state=Reservation.State.ACTIVE,
                ).update(state=Reservation.State.RECONCILIATION)
                from apps.payments.models import PaymentException

                PaymentException.objects.get_or_create(
                    attempt=attempt,
                    defaults={
                        "kind": "inventory_reservation_mismatch",
                        "description": "Payment was verified, but the complete matching inventory reservation was unavailable. Order fulfillment is blocked for administrator review.",
                    },
                )
            else:
                transition_order(
                    order=order,
                    new_status=Order.Status.PROCESSING,
                    reason="Server-side gateway verification confirmed payment.",
                    actor=None,
                )
        else:
            from apps.payments.models import PaymentException

            Reservation.objects.filter(
                order=order,
                state=Reservation.State.ACTIVE,
            ).update(state=Reservation.State.RECONCILIATION)
            PaymentException.objects.get_or_create(
                attempt=attempt,
                defaults={
                    "kind": "late_success",
                    "description": "Verified payment arrived after the payment deadline or after the order left Pending Payment. No automatic reactivation or fulfillment was performed; administrator resolution is required.",
                },
            )
    elif result == "failure":
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status=PaymentAttempt.Status.FAILED,
            reason="Gateway server-side verification confirmed payment failure.",
        )
        payment_states = list(order.payment_attempts.values_list("status", flat=True))
        if all(
            state in {PaymentAttempt.Status.FAILED, PaymentAttempt.Status.EXPIRED}
            for state in payment_states
        ) and reservation_window_elapsed(order):
            release_order_reservations(
                order, "Verified payment failure after the 15-minute reservation window"
            )
    else:
        if attempt.status != PaymentAttempt.Status.RECONCILE:
            attempt = transition_payment_attempt(
                attempt=attempt,
                new_status=PaymentAttempt.Status.RECONCILE,
                reason="Gateway result is unknown or reference verification did not match.",
            )
        attempt.reconciliation_started_at = (
            attempt.reconciliation_started_at or timezone.now()
        )
        attempt.next_reconciliation_at = timezone.now()
        attempt.save(
            update_fields=[
                "reconciliation_started_at",
                "next_reconciliation_at",
            ]
        )
        Reservation.objects.filter(
            order=order,
            state=Reservation.State.ACTIVE,
        ).update(state=Reservation.State.RECONCILIATION)
    return attempt
