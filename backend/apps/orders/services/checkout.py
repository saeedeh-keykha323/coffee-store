import hashlib
import hmac
import json
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Address
from apps.cart.models import Cart
from apps.catalog.models import Product, ProductVariant
from apps.inventory.services.stock import InsufficientStock, reserve_order_stock
from apps.orders.models import Order, OrderItem, OrderStatusHistory
from apps.shipping.models import ShippingConfiguration
from common.money import validate_rial_amount


class CheckoutUnavailable(Exception):
    pass


class PriceChanged(Exception):
    def __init__(self, changes):
        self.changes = changes
        super().__init__("Cart prices have changed; customer confirmation is required.")


def _cart_fingerprint(items, shipping_fee_rial=None):
    snapshot = [
        {
            "variant_id": item.variant_id,
            "quantity": item.quantity,
            "unit_price_rial": item.variant.price_rial,
            "price_at_add_rial": item.price_at_add_rial,
            "sku": item.variant.sku,
            "product_name": item.variant.product.name,
            "variant_title": item.variant.title,
        }
        for item in items
    ]
    payload = json.dumps(
        {"items": snapshot, "shipping_fee_rial": shipping_fee_rial},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _checkout_request_fingerprint(
    *, cart_fingerprint, address, confirm_price_changes, confirmed_prices
):
    normalized_prices = {
        str(key): int(value)
        for key, value in sorted(
            (confirmed_prices or {}).items(), key=lambda item: str(item[0])
        )
    }
    address_snapshot = {
        key: getattr(address, key)
        for key in [
            "recipient_name",
            "recipient_mobile",
            "province",
            "city",
            "postal_code",
            "full_address",
            "building_number",
            "unit",
            "delivery_note",
        ]
    }
    payload = {
        "cart_fingerprint": cart_fingerprint,
        "address_public_id": str(address.public_id),
        "address_snapshot": address_snapshot,
        "confirm_price_changes": bool(confirm_price_changes),
        "confirmed_prices": normalized_prices,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@transaction.atomic
def create_order(
    *,
    user,
    address,
    idempotency_key,
    cart_fingerprint=None,
    confirm_price_changes=False,
    confirmed_prices=None,
):
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.strip()
        or len(idempotency_key) > 100
    ):
        raise CheckoutUnavailable("A valid idempotency key is required.")
    idempotency_key = idempotency_key.strip()
    if cart_fingerprint is not None and (
        not isinstance(cart_fingerprint, str) or len(cart_fingerprint) != 64
    ):
        raise CheckoutUnavailable("A valid cart fingerprint is required.")
    user = user.__class__.objects.select_for_update().get(pk=user.pk)
    if not user.is_active or not user.is_phone_verified:
        raise CheckoutUnavailable("Verified active account required.")
    if getattr(address, "user_id", None) != user.pk:
        raise CheckoutUnavailable("Shipping address must belong to the customer.")
    try:
        address = Address.objects.select_for_update().get(pk=address.pk, user=user)
    except Address.DoesNotExist as exc:
        raise CheckoutUnavailable("Shipping address is no longer available.") from exc

    existing = Order.objects.filter(user=user, idempotency_key=idempotency_key).first()
    if existing:
        if cart_fingerprint is not None:
            incoming_fingerprint = _checkout_request_fingerprint(
                cart_fingerprint=cart_fingerprint,
                address=address,
                confirm_price_changes=confirm_price_changes,
                confirmed_prices=confirmed_prices,
            )
            if existing.idempotency_fingerprint and not hmac.compare_digest(
                existing.idempotency_fingerprint,
                incoming_fingerprint,
            ):
                raise CheckoutUnavailable(
                    "Idempotency key was reused with a different checkout payload."
                )
        return existing

    config = (
        ShippingConfiguration.objects.select_for_update()
        .filter(is_configured=True)
        .first()
    )
    if not config or not config.is_configured:
        raise CheckoutUnavailable("Shipping fee is not configured.")
    try:
        validate_rial_amount(config.fee_rial)
    except ValueError as exc:
        raise CheckoutUnavailable(
            "Shipping configuration contains an invalid Rial amount."
        ) from exc
    cart, _ = Cart.objects.get_or_create(user=user)
    cart = Cart.objects.select_for_update().get(pk=cart.pk)
    items = list(
        cart.items.select_related("variant", "variant__product").order_by("variant_id")
    )
    if not items:
        raise CheckoutUnavailable("Cart is empty.")
    if any(item.quantity > 10 or item.quantity < 1 for item in items):
        raise CheckoutUnavailable("Cart quantity is invalid.")

    variant_ids = [item.variant_id for item in items]
    locked_variants = {
        variant.pk: variant
        for variant in ProductVariant.objects.select_for_update()
        .filter(
            pk__in=variant_ids,
        )
        .order_by("pk")
    }
    product_ids = sorted({variant.product_id for variant in locked_variants.values()})
    locked_products = {
        product.pk: product
        for product in Product.objects.select_for_update()
        .filter(pk__in=product_ids)
        .order_by("pk")
    }
    for item in items:
        variant = locked_variants.get(item.variant_id)
        if variant is None or variant.product_id not in locked_products:
            raise CheckoutUnavailable("A cart item is no longer available.")
        variant.product = locked_products[variant.product_id]
        item.variant = variant

    current_cart_fingerprint = _cart_fingerprint(items, config.fee_rial)
    if cart_fingerprint is not None and not hmac.compare_digest(
        cart_fingerprint, current_cart_fingerprint
    ):
        raise CheckoutUnavailable(
            "Cart changed after checkout summary; refresh the checkout page."
        )
    request_fingerprint = _checkout_request_fingerprint(
        cart_fingerprint=current_cart_fingerprint,
        address=address,
        confirm_price_changes=confirm_price_changes,
        confirmed_prices=confirmed_prices,
    )

    price_changes = [
        {
            "variant_id": item.variant_id,
            "sku": item.variant.sku,
            "product": item.variant.product.name,
            "variant": item.variant.title,
            "old_price_rial": item.price_at_add_rial,
            "current_price_rial": item.variant.price_rial,
            "quantity": item.quantity,
        }
        for item in items
        if item.price_at_add_rial is not None
        and item.price_at_add_rial != item.variant.price_rial
    ]
    if price_changes:
        if not confirm_price_changes:
            raise PriceChanged(price_changes)
        confirmed_prices = confirmed_prices or {}
        for change in price_changes:
            if (
                str(change["variant_id"]) not in confirmed_prices
                or confirmed_prices[str(change["variant_id"])]
                != change["current_price_rial"]
            ):
                raise PriceChanged(price_changes)
    subtotal = 0
    for item in items:
        variant = item.variant
        if not variant.is_active or not variant.product.is_active:
            raise CheckoutUnavailable("A cart item is unavailable.")
        try:
            validate_rial_amount(variant.price_rial)
        except ValueError as exc:
            raise CheckoutUnavailable(
                "A cart item contains an invalid Rial price."
            ) from exc
        subtotal += variant.price_rial * item.quantity
    try:
        total = validate_rial_amount(subtotal + config.fee_rial)
    except ValueError as exc:
        raise CheckoutUnavailable("Order total is not a valid Rial amount.") from exc
    address_data = {
        k: getattr(address, k)
        for k in [
            "recipient_name",
            "recipient_mobile",
            "province",
            "city",
            "postal_code",
            "full_address",
            "building_number",
            "unit",
            "delivery_note",
        ]
    }
    order = Order.objects.create(
        user=user,
        subtotal_rial=subtotal,
        shipping_rial=config.fee_rial,
        total_rial=total,
        address_snapshot=address_data,
        idempotency_key=idempotency_key,
        idempotency_fingerprint=request_fingerprint,
        payment_deadline=timezone.now() + timedelta(minutes=15),
    )
    for item in items:
        v = item.variant
        OrderItem.objects.create(
            order=order,
            variant=v,
            product_name=v.product.name,
            variant_title=v.title,
            sku=v.sku,
            unit_price_rial=v.price_rial,
            quantity=item.quantity,
            line_total_rial=v.price_rial * item.quantity,
        )
    reserve_order_stock(order)
    cart.items.all().delete()
    OrderStatusHistory.objects.create(
        order=order, new_status=order.status, actor=user, reason="Checkout created"
    )
    return order


def checkout_summary(*, user):
    cart = Cart.objects.filter(user=user).first()
    items = (
        []
        if cart is None
        else list(
            cart.items.select_related("variant", "variant__product").order_by(
                "variant_id"
            )
        )
    )
    subtotal = 0
    price_changes = []
    rows = []
    for item in items:
        variant = item.variant
        line = variant.price_rial * item.quantity
        subtotal += line
        changed = (
            item.price_at_add_rial is not None
            and item.price_at_add_rial != variant.price_rial
        )
        row = {
            "variant_id": variant.pk,
            "sku": variant.sku,
            "product": variant.product.name,
            "variant": variant.title,
            "quantity": item.quantity,
            "unit_price_rial": variant.price_rial,
            "line_total_rial": line,
            "price_changed": changed,
        }
        rows.append(row)
        if changed:
            price_changes.append(
                {
                    "variant_id": variant.pk,
                    "sku": variant.sku,
                    "product": variant.product.name,
                    "variant": variant.title,
                    "old_price_rial": item.price_at_add_rial,
                    "current_price_rial": variant.price_rial,
                    "quantity": item.quantity,
                }
            )
    config = ShippingConfiguration.objects.filter(is_configured=True).first()
    configured = bool(config and config.is_configured)
    shipping = config.fee_rial if configured else None
    cart_fingerprint = _cart_fingerprint(items, shipping)
    total = validate_rial_amount(subtotal + shipping) if configured else None
    return {
        "items": rows,
        "cart_fingerprint": cart_fingerprint,
        "subtotal_rial": validate_rial_amount(subtotal),
        "shipping_configured": configured,
        "shipping_rial": shipping,
        "total_rial": total,
        "price_changes": price_changes,
    }
