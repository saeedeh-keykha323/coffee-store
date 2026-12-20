from django.db import transaction
from django.utils import timezone

from apps.inventory.services.stock import reservation_window_elapsed
from apps.orders.models import Order, OrderStatusHistory
from apps.shipping.models import Shipment
from common.domain_rules import can_release_inventory, is_order_transition_allowed


class InvalidOrderTransition(Exception):
    pass


@transaction.atomic
def transition_order(*, order, new_status, reason, actor=None):
    if not reason or not reason.strip():
        raise InvalidOrderTransition("A transition reason is required.")
    locked = Order.objects.select_for_update().get(pk=order.pk)
    payment_states = list(locked.payment_attempts.values_list("status", flat=True))
    payment_verified = "succeeded" in payment_states
    if new_status in {Order.Status.CANCELLED, Order.Status.EXPIRED}:
        if not can_release_inventory(payment_states):
            raise InvalidOrderTransition(
                "An order with successful or unresolved payment attempts cannot be closed automatically."
            )
        if not reservation_window_elapsed(locked):
            raise InvalidOrderTransition(
                "The 15-minute inventory reservation window has not elapsed."
            )
    if not is_order_transition_allowed(
        locked.status, new_status, payment_verified=payment_verified
    ):
        raise InvalidOrderTransition(
            f"Transition {locked.status} -> {new_status} is not allowed."
        )
    shipment = None
    if new_status in {Order.Status.SHIPPED, Order.Status.DELIVERED}:
        try:
            shipment = locked.shipment
        except Shipment.DoesNotExist:
            raise InvalidOrderTransition(
                "Shipping information must be recorded before shipment status changes."
            )
        if new_status == Order.Status.SHIPPED and (
            not shipment.carrier_name.strip() or not shipment.tracking_code.strip()
        ):
            raise InvalidOrderTransition(
                "Carrier and tracking code are required before shipping."
            )
    previous = locked.status
    locked.status = new_status
    locked.save(update_fields=["status", "updated_at"])
    if shipment and new_status == Order.Status.SHIPPED and shipment.shipped_at is None:
        shipment.shipped_at = timezone.now()
        shipment.save(update_fields=["shipped_at"])
    if (
        shipment
        and new_status == Order.Status.DELIVERED
        and shipment.delivered_at is None
    ):
        shipment.delivered_at = timezone.now()
        shipment.save(update_fields=["delivered_at"])
    OrderStatusHistory.objects.create(
        order=locked,
        previous_status=previous,
        new_status=new_status,
        actor=actor,
        reason=reason.strip()[:255],
    )
    return locked


@transaction.atomic
def cancel_paid_order(
    *, order, reason, refund_reference, refund_confirmed, stock_restorable, actor
):
    """Manual paid-order cancellation; refund is external and never automatic."""
    from apps.inventory.models import Reservation, StockMovement

    if (
        not reason
        or not reason.strip()
        or not refund_reference
        or not refund_reference.strip()
        or not refund_confirmed
    ):
        raise InvalidOrderTransition(
            "A reason, external refund reference, and refund confirmation are required."
        )
    locked = Order.objects.select_for_update().get(pk=order.pk)
    if locked.status != Order.Status.PROCESSING:
        raise InvalidOrderTransition(
            "Only processing paid orders can use this manual cancellation workflow."
        )
    if not locked.payment_attempts.filter(status="succeeded").exists():
        raise InvalidOrderTransition(
            "Verified payment is required for paid-order cancellation."
        )
    now = timezone.now()
    locked.status = Order.Status.CANCELLED
    locked.cancellation_reason = reason.strip()
    locked.manual_refund_reference = refund_reference.strip()
    locked.manual_refund_confirmed_at = now
    locked.save(
        update_fields=[
            "status",
            "cancellation_reason",
            "manual_refund_reference",
            "manual_refund_confirmed_at",
            "updated_at",
        ]
    )
    if stock_restorable:
        for reservation in (
            Reservation.objects.select_for_update()
            .filter(order=locked, state=Reservation.State.COMMITTED)
            .select_related("stock")
        ):
            stock = reservation.stock.__class__.objects.select_for_update().get(
                pk=reservation.stock_id
            )
            stock.physical_quantity += reservation.quantity
            stock.save(update_fields=["physical_quantity", "updated_at"])
            StockMovement.objects.create(
                stock=stock,
                kind=StockMovement.Kind.RESTORED,
                quantity=reservation.quantity,
                reason=f"Restored after confirmed paid-order cancellation {locked.order_number}: {reason.strip()}"[
                    :255
                ],
                actor=actor,
            )
        locked.stock_restoration_confirmed_at = now
        locked.save(update_fields=["stock_restoration_confirmed_at", "updated_at"])
    OrderStatusHistory.objects.create(
        order=locked,
        previous_status=Order.Status.PROCESSING,
        new_status=Order.Status.CANCELLED,
        actor=actor,
        reason=f"Manual paid-order cancellation. Refund reference: {refund_reference.strip()}. {reason.strip()}"[
            :255
        ],
    )
    return locked


@transaction.atomic
def cancel_unpaid_order(*, order, reason, actor=None):
    from apps.inventory.services.stock import (
        release_order_reservations,
        reservation_window_elapsed,
    )

    locked = Order.objects.select_for_update().get(pk=order.pk)
    if locked.status != Order.Status.PENDING:
        raise InvalidOrderTransition(
            "Only pending unpaid orders can be cancelled through this workflow."
        )
    payment_states = list(locked.payment_attempts.values_list("status", flat=True))
    if not can_release_inventory(payment_states):
        raise InvalidOrderTransition(
            "Payment must be conclusively negative before cancellation."
        )
    if not reservation_window_elapsed(locked):
        raise InvalidOrderTransition(
            "The 15-minute inventory reservation window has not elapsed."
        )
    release_order_reservations(locked, reason)
    return transition_order(
        order=locked, new_status=Order.Status.CANCELLED, reason=reason, actor=actor
    )
