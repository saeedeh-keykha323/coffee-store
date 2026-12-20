import secrets

from django.db import models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending_payment", "Pending Payment"
        PROCESSING = "processing", "Processing"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    order_number = models.CharField(max_length=24, unique=True, editable=False)
    user = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="orders"
    )
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.PENDING
    )
    subtotal_rial = models.PositiveBigIntegerField()
    shipping_rial = models.PositiveBigIntegerField()
    total_rial = models.PositiveBigIntegerField()
    shipping_fee_policy = models.CharField(max_length=80, default="fixed-v1")
    address_snapshot = models.JSONField()
    idempotency_key = models.CharField(max_length=100)
    idempotency_fingerprint = models.CharField(max_length=64, blank=True, default="")
    payment_deadline = models.DateTimeField()
    cancellation_reason = models.CharField(max_length=255, blank=True)
    manual_refund_reference = models.CharField(max_length=160, blank=True)
    manual_refund_confirmed_at = models.DateTimeField(null=True, blank=True)
    stock_restoration_confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"], name="unique_checkout_idempotency"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    total_rial=models.F("subtotal_rial") + models.F("shipping_rial")
                ),
                name="order_total_matches_parts",
            ),
            models.CheckConstraint(
                condition=Exact(Mod(F("subtotal_rial"), Value(10)), Value(0))
                & Exact(Mod(F("shipping_rial"), Value(10)), Value(0))
                & Exact(Mod(F("total_rial"), Value(10)), Value(0)),
                name="order_amounts_rial_valid",
            ),
        ]
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = "CF-" + secrets.token_hex(6).upper()
        super().save(*args, **kwargs)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT)
    product_name = models.CharField(max_length=200)
    variant_title = models.CharField(max_length=120)
    sku = models.CharField(max_length=64)
    unit_price_rial = models.PositiveBigIntegerField()
    quantity = models.PositiveSmallIntegerField()
    line_total_rial = models.PositiveBigIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    line_total_rial=models.F("unit_price_rial") * models.F("quantity")
                ),
                name="order_item_total_matches",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1, quantity__lte=10),
                name="order_item_quantity_1_10",
            ),
            models.CheckConstraint(
                condition=Exact(Mod(F("unit_price_rial"), Value(10)), Value(0))
                & Exact(Mod(F("line_total_rial"), Value(10)), Value(0)),
                name="order_item_amounts_rial_valid",
            ),
        ]


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(
        Order, on_delete=models.PROTECT, related_name="status_history"
    )
    previous_status = models.CharField(max_length=24, blank=True)
    new_status = models.CharField(max_length=24)
    actor = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT
    )
    reason = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
