from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.inventory.models import Reservation, Stock, StockMovement
from apps.orders.models import Order
from common.domain_rules import can_release_inventory


class InsufficientStock(Exception):
    pass


@transaction.atomic
def reserve_order_stock(order: Order):
    items = list(order.items.select_related("variant").order_by("variant_id"))
    if not items:
        raise InsufficientStock("An order without items cannot reserve inventory.")
    existing = list(
        Reservation.objects.select_for_update()
        .filter(
            order=order,
            state__in=[Reservation.State.ACTIVE, Reservation.State.RECONCILIATION],
        )
        .order_by("stock_id", "pk")
    )
    if existing:
        expected = {item.variant_id: item.quantity for item in items}
        actual = {
            reservation.stock.variant_id: reservation.quantity
            for reservation in existing
        }
        if len(existing) == len(items) and actual == expected:
            return max(reservation.expires_at for reservation in existing)
        raise InsufficientStock(
            "A partial reservation exists; manual reconciliation is required."
        )
    reserved_at = timezone.now()
    expires = reserved_at + timedelta(minutes=15)
    for item in items:
        stock = Stock.objects.select_for_update().filter(variant=item.variant).first()
        if stock is None or stock.available_quantity < item.quantity:
            raise InsufficientStock(f"Insufficient stock for {item.sku}")
        stock.reserved_quantity += item.quantity
        stock.save(update_fields=["reserved_quantity", "updated_at"])
        Reservation.objects.create(
            order=order,
            stock=stock,
            quantity=item.quantity,
            expires_at=expires,
            created_at=reserved_at,
        )
        StockMovement.objects.create(
            stock=stock,
            kind="reserved",
            quantity=item.quantity,
            reason=f"Reservation for {order.order_number}",
        )
    return expires


@transaction.atomic
def reservation_window_elapsed(order: Order, *, now=None) -> bool:
    now = now or timezone.now()
    return not order.reservations.filter(
        state__in=[Reservation.State.ACTIVE, Reservation.State.RECONCILIATION],
        expires_at__gt=now,
    ).exists()


@transaction.atomic
def release_order_reservations(
    order: Order, reason: str, *, allow_verified_payment=False
):
    if not reason or not reason.strip():
        raise ValueError("A release reason is required.")
    order = Order.objects.select_for_update().get(pk=order.pk)
    now = timezone.now()
    payment_states = list(order.payment_attempts.values_list("status", flat=True))
    if not can_release_inventory(payment_states):
        permitted_manual_refund = (
            allow_verified_payment
            and payment_states.count("succeeded") == 1
            and all(
                state in {"succeeded", "failed", "expired"} for state in payment_states
            )
        )
        if not permitted_manual_refund:
            raise InsufficientStock(
                "Inventory cannot be released while any payment outcome is successful or unresolved."
            )
    reservations = list(
        Reservation.objects.select_for_update()
        .filter(
            order=order,
            state__in=[Reservation.State.ACTIVE, Reservation.State.RECONCILIATION],
        )
        .select_related("stock")
        .order_by("stock_id", "pk")
    )
    if any(reservation.expires_at > now for reservation in reservations):
        raise InsufficientStock(
            "The approved 15-minute inventory reservation window has not elapsed."
        )
    if not reservations:
        # Repeated release after a completed release/commit is idempotent, but
        # a completely missing reservation ledger is not silently accepted.
        if order.items.exists() and not order.reservations.exists():
            raise InsufficientStock(
                "Reservation ledger is missing; inventory release requires manual review."
            )
        return

    expected = {item.variant_id: item.quantity for item in order.items.all()}
    actual = {
        reservation.stock.variant_id: reservation.quantity
        for reservation in reservations
    }
    if not expected or len(reservations) != len(expected) or actual != expected:
        raise InsufficientStock(
            "A complete matching reservation ledger is required before release."
        )

    locked_stocks = {}
    for reservation in reservations:
        stock = Stock.objects.select_for_update().get(pk=reservation.stock_id)
        if stock.reserved_quantity < reservation.quantity:
            raise InsufficientStock(
                "Reserved stock counter is inconsistent; release was blocked."
            )
        locked_stocks[stock.pk] = stock

    for reservation in reservations:
        stock = locked_stocks[reservation.stock_id]
        stock.reserved_quantity -= reservation.quantity
        stock.save(update_fields=["reserved_quantity", "updated_at"])
        reservation.state = Reservation.State.RELEASED
        reservation.save(update_fields=["state"])
        StockMovement.objects.create(
            stock=stock,
            kind="released",
            quantity=reservation.quantity,
            reason=reason.strip()[:255],
        )


@transaction.atomic
def commit_order_reservations(order: Order):
    order = Order.objects.select_for_update().get(pk=order.pk)
    reservations = list(
        Reservation.objects.select_for_update()
        .filter(
            order=order,
            state__in=[Reservation.State.ACTIVE, Reservation.State.RECONCILIATION],
        )
        .select_related("stock")
        .order_by("stock_id", "pk")
    )
    expected = {item.variant_id: item.quantity for item in order.items.all()}
    actual = {
        reservation.stock.variant_id: reservation.quantity
        for reservation in reservations
    }
    if not expected or len(reservations) != len(expected) or actual != expected:
        raise InsufficientStock(
            "A complete matching inventory reservation is required before sale commitment."
        )

    for reservation in reservations:
        stock = Stock.objects.select_for_update().get(pk=reservation.stock_id)
        if (
            stock.physical_quantity < reservation.quantity
            or stock.reserved_quantity < reservation.quantity
        ):
            raise InsufficientStock(
                "Reserved stock is inconsistent; sale commitment was blocked."
            )
        stock.physical_quantity -= reservation.quantity
        stock.reserved_quantity -= reservation.quantity
        stock.save(
            update_fields=["physical_quantity", "reserved_quantity", "updated_at"]
        )
        reservation.state = Reservation.State.COMMITTED
        reservation.save(update_fields=["state"])
        StockMovement.objects.create(
            stock=stock,
            kind="sold",
            quantity=-reservation.quantity,
            reason=f"Sale for {order.order_number}",
        )


@transaction.atomic
def adjust_stock(*, variant, delta: int, reason: str, actor=None):
    """Apply an audited physical-stock adjustment; never alter reserved units."""
    if isinstance(delta, bool) or not isinstance(delta, int) or delta == 0:
        raise ValueError("Stock adjustment must be a non-zero integer.")
    if not reason or not reason.strip():
        raise ValueError("A stock adjustment reason is required.")
    stock = Stock.objects.select_for_update().get(variant=variant)
    new_quantity = stock.physical_quantity + delta
    if new_quantity < stock.reserved_quantity:
        raise InsufficientStock(
            "Adjustment cannot reduce physical stock below reserved stock."
        )
    if new_quantity < 0:
        raise InsufficientStock("Physical stock cannot become negative.")
    stock.physical_quantity = new_quantity
    stock.save(update_fields=["physical_quantity", "updated_at"])
    StockMovement.objects.create(
        stock=stock,
        kind=StockMovement.Kind.ADJUSTMENT,
        quantity=delta,
        reason=reason.strip(),
        actor=actor,
    )
    return stock
