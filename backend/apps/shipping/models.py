from django.db import models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


class ShippingConfiguration(models.Model):
    fee_rial = models.PositiveBigIntegerField(default=0)
    is_configured = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_configured"],
                condition=models.Q(is_configured=True),
                name="one_configured_shipping_fee",
            ),
            models.CheckConstraint(
                condition=Exact(Mod(F("fee_rial"), Value(10)), Value(0)),
                name="shipping_fee_rial_valid",
            ),
        ]


class Shipment(models.Model):
    order = models.OneToOneField(
        "orders.Order", on_delete=models.PROTECT, related_name="shipment"
    )
    carrier_name = models.CharField(max_length=100, blank=True)
    tracking_code = models.CharField(max_length=120, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)


class StoreContactSettings(models.Model):
    singleton_key = models.PositiveSmallIntegerField(
        default=1, unique=True, editable=False
    )
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    support_hours = models.CharField(max_length=160, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(singleton_key=1),
                name="store_contact_singleton_key_one",
            )
        ]

    def __str__(self):
        return "Store contact settings"
