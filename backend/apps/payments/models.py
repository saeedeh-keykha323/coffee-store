from django.db import models
from django.db.models import F, Q, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


class PaymentAttempt(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        INITIATION_PENDING = "initiation_pending", "Initiation Pending"
        AWAITING = "awaiting_customer", "Awaiting Customer"
        VERIFYING = "verification_pending", "Verification Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        EXPIRED = "expired", "Expired"
        RECONCILE = "reconciliation_required", "Reconciliation Required"

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="payment_attempts",
    )
    attempt_number = models.PositiveSmallIntegerField()
    amount_rial = models.PositiveBigIntegerField()
    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.CREATED,
    )

    gateway_reference = models.CharField(max_length=160, blank=True)
    idempotency_key = models.CharField(max_length=100, unique=True)
    gateway_payload = models.JSONField(default=dict, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    reconciliation_started_at = models.DateTimeField(null=True, blank=True)
    next_reconciliation_at = models.DateTimeField(null=True, blank=True)
    reconciliation_checks = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "attempt_number"],
                name="unique_order_payment_attempt",
            ),
            models.UniqueConstraint(
                fields=["gateway_reference"],
                condition=~Q(gateway_reference=""),
                name="unique_payment_gateway_reference",
            ),
            models.CheckConstraint(
                condition=Q(attempt_number__gte=1, attempt_number__lte=3),
                name="payment_attempt_number_1_3",
            ),
            models.CheckConstraint(
                condition=Exact(
                    Mod(F("amount_rial"), Value(10)),
                    Value(0),
                ),
                name="payment_amount_rial_valid",
            ),
        ]


class PaymentEvent(models.Model):
    attempt = models.ForeignKey(
        PaymentAttempt,
        on_delete=models.PROTECT,
        related_name="events",
    )
    event_key = models.CharField(max_length=160, unique=True)
    event_type = models.CharField(max_length=60)
    payload_digest = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)


class PaymentException(models.Model):
    attempt = models.OneToOneField(
        PaymentAttempt,
        on_delete=models.PROTECT,
        related_name="operational_exception",
    )
    kind = models.CharField(max_length=40)
    description = models.TextField()
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )
    created_at = models.DateTimeField(auto_now_add=True)


class PaymentAttemptStatusHistory(models.Model):
    attempt = models.ForeignKey(
        PaymentAttempt,
        on_delete=models.PROTECT,
        related_name="status_history",
    )
    previous_status = models.CharField(max_length=32, blank=True)
    new_status = models.CharField(max_length=32)
    reason = models.CharField(max_length=255)
    actor = models.ForeignKey(
        "accounts.User",
        null=True,
        on_delete=models.PROTECT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
