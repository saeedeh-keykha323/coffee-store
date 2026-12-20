from django.db import models
from django.db.models import F, Q, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


class Cart(models.Model):
    user = models.OneToOneField(
        "accounts.User", on_delete=models.CASCADE, related_name="cart"
    )
    updated_at = models.DateTimeField(auto_now=True)


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField()
    price_at_add_rial = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "variant"], name="unique_variant_per_cart"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1, quantity__lte=10),
                name="cart_quantity_1_10",
            ),
            models.CheckConstraint(
                condition=Q(price_at_add_rial__isnull=True)
                | Exact(Mod(F("price_at_add_rial"), Value(10)), Value(0)),
                name="cart_price_at_add_rial_valid",
            ),
        ]
