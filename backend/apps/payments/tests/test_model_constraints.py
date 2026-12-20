from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.orders.models import Order
from apps.payments.models import PaymentAttempt


class PaymentAmountConstraintTests(TestCase):
    def test_payment_amount_must_be_a_multiple_of_ten_rial(self):
        user = User.objects.create_user(
            mobile="+989121234567", password="SafePassword!123"
        )
        order = Order.objects.create(
            user=user,
            subtotal_rial=10_000,
            shipping_rial=0,
            total_rial=10_000,
            address_snapshot={},
            idempotency_key="payment-order",
            payment_deadline=timezone.now(),
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentAttempt.objects.create(
                    order=order,
                    attempt_number=1,
                    amount_rial=10_001,
                    idempotency_key="invalid-payment-amount",
                )
