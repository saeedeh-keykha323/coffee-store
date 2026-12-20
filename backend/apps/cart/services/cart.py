from django.db import transaction

from apps.cart.models import Cart, CartItem
from apps.inventory.models import Stock
from common.domain_rules import validate_quantity


class CartRuleError(Exception):
    pass


@transaction.atomic
def add_item(user, variant, quantity):
    try:
        validate_quantity(quantity)
    except ValueError as exc:
        raise CartRuleError(str(exc)) from exc
    if not variant.is_active or not variant.product.is_active:
        raise CartRuleError("Variant unavailable.")
    # Lock order is Cart -> Stock, matching checkout and cart update paths.
    cart, _ = Cart.objects.get_or_create(user=user)
    cart = Cart.objects.select_for_update().get(pk=cart.pk)
    stock = Stock.objects.select_for_update().filter(variant=variant).first()
    if not stock or stock.available_quantity < quantity:
        raise CartRuleError("Insufficient available stock.")
    item = (
        CartItem.objects.select_for_update().filter(cart=cart, variant=variant).first()
    )
    new_quantity = quantity + (item.quantity if item else 0)
    if new_quantity > 10 or new_quantity > stock.available_quantity:
        raise CartRuleError("Requested quantity exceeds available stock or cart limit.")
    if item:
        item.quantity = new_quantity
        item.save(update_fields=["quantity"])
    else:
        item = CartItem.objects.create(
            cart=cart,
            variant=variant,
            quantity=quantity,
            price_at_add_rial=variant.price_rial,
        )
    return item
