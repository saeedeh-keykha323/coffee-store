from django.db import models
from django.utils import timezone


class Stock(models.Model):
    variant = models.OneToOneField(
        "catalog.ProductVariant", on_delete=models.PROTECT, related_name="stock"
    )
    physical_quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def available_quantity(self):
        return self.physical_quantity - self.reserved_quantity

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    reserved_quantity__lte=models.F("physical_quantity")
                ),
                name="stock_reserved_lte_physical",
            )
        ]


class StockMovement(models.Model):
    class Kind(models.TextChoices):
        ADJUSTMENT = "adjustment"
        RESERVED = "reserved"
        RELEASED = "released"
        SOLD = "sold"
        RESTORED = "restored"

    stock = models.ForeignKey(Stock, on_delete=models.PROTECT, related_name="movements")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    quantity = models.IntegerField()
    reason = models.CharField(max_length=255)
    actor = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(quantity=0), name="stock_movement_nonzero"
            )
        ]


class Reservation(models.Model):
    class State(models.TextChoices):
        ACTIVE = "active"
        COMMITTED = "committed"
        RELEASED = "released"
        RECONCILIATION = "reconciliation"

    order = models.ForeignKey(
        "orders.Order", on_delete=models.PROTECT, related_name="reservations"
    )
    stock = models.ForeignKey(Stock, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    state = models.CharField(max_length=20, choices=State.choices, default=State.ACTIVE)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1, quantity__lte=10),
                name="reservation_quantity_1_10",
            )
        ]
