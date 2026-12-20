from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import Address, User
from apps.cart.models import Cart, CartItem
from apps.catalog.models import Category, Product, ProductVariant
from apps.inventory.models import Reservation, Stock
from apps.orders.models import Order
from apps.orders.services.checkout import CheckoutUnavailable, create_order
from apps.payments.models import PaymentAttempt
from apps.payments.services.payments import apply_verified_result
from apps.shipping.models import ShippingConfiguration


class CheckoutWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_phone_verified=True,
            is_active=True,
        )
        self.address = Address.objects.create(
            user=self.user,
            recipient_name="Test Buyer",
            recipient_mobile="+989121234567",
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Test address",
            building_number="1",
        )
        category = Category.objects.create(name="Coffee", slug="coffee")
        product = Product.objects.create(
            category=category,
            name="Arabica",
            slug="arabica",
            product_type="coffee",
            description="Test",
        )
        self.variant = ProductVariant.objects.create(
            product=product, sku="ARB-250", title="250g", price_rial=100000
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=self.variant,
            defaults={"physical_quantity": 5, "reserved_quantity": 0},
        )
        self.cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(
            cart=self.cart, variant=self.variant, quantity=2, price_at_add_rial=100000
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)

    def test_checkout_snapshots_prices_address_reserves_stock_and_clears_cart(self):
        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-001"
        )
        self.assertEqual(order.total_rial, 220000)
        self.assertEqual(order.address_snapshot["city"], "Tehran")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertFalse(self.cart.items.exists())

    def test_checkout_idempotency_returns_same_order(self):
        first = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-002"
        )
        second = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-002"
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Order.objects.filter(user=self.user).count(), 1)


class PaymentIdempotencyTests(CheckoutWorkflowTests):
    def test_duplicate_success_callback_commits_stock_once(self):
        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-003"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-001",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-001",
            reference="provider-ref",
            result="success",
            payload={"event": "one"},
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-001",
            reference="provider-ref",
            result="success",
            payload={"event": "one"},
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.physical_quantity, 3)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_unknown_payment_keeps_inventory_reserved(self):
        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-004"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-002",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-unknown",
            reference="provider-ref",
            result="unknown",
            payload={"event": "unknown"},
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertTrue(
            Reservation.objects.filter(
                order=order, state=Reservation.State.RECONCILIATION
            ).exists()
        )

    def test_paid_cancellation_requires_external_refund_and_restores_only_confirmed_stock(
        self,
    ):
        from apps.orders.services.lifecycle import (
            InvalidOrderTransition,
            cancel_paid_order,
        )

        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-005"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-003",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-paid",
            reference="provider-ref",
            result="success",
            payload={"event": "paid"},
        )
        with self.assertRaises(InvalidOrderTransition):
            cancel_paid_order(
                order=order,
                reason="Buyer request",
                refund_reference="",
                refund_confirmed=False,
                stock_restorable=True,
                actor=self.user,
            )
        cancel_paid_order(
            order=order,
            reason="Buyer request",
            refund_reference="REFUND-123",
            refund_confirmed=True,
            stock_restorable=True,
            actor=self.user,
        )
        self.stock.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock.physical_quantity, 5)

    def test_success_after_verified_failure_does_not_reactivate_order_or_restore_stock(
        self,
    ):
        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-006"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-004",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-failed",
            reference="provider-ref",
            result="failure",
            payload={"event": "failure"},
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-late-success",
            reference="provider-ref",
            result="success",
            payload={"event": "late-success"},
        )
        self.stock.refresh_from_db()
        attempt.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.FAILED)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(self.stock.physical_quantity, 5)
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_verified_failure_after_reservation_expiry_releases_inventory(self):
        order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="checkout-failure-after-expiry",
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-failure-after-expiry",
        )
        order.payment_deadline = timezone.now() - timedelta(seconds=1)
        order.save(update_fields=["payment_deadline"])
        Reservation.objects.filter(order=order).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-failure-after-expiry",
            reference="provider-ref",
            result="failure",
            payload={"event": "failure-after-expiry"},
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 0)
        self.assertEqual(
            Reservation.objects.get(order=order).state, Reservation.State.RELEASED
        )

    def test_unknown_payment_after_reservation_expiry_still_keeps_inventory(self):
        order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="checkout-unknown-after-expiry",
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-unknown-after-expiry",
        )
        order.payment_deadline = timezone.now() - timedelta(seconds=1)
        order.save(update_fields=["payment_deadline"])
        Reservation.objects.filter(order=order).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-unknown-after-expiry",
            reference="provider-ref",
            result="unknown",
            payload={"event": "unknown-after-expiry"},
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertEqual(
            Reservation.objects.get(order=order).state, Reservation.State.RECONCILIATION
        )

    def test_unknown_then_verified_failure_after_expiry_releases_exactly_once(self):
        from apps.inventory.services.stock import release_order_reservations

        order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="checkout-unknown-then-failed",
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-unknown-then-failed",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-first-unknown",
            reference="provider-ref",
            result="unknown",
            payload={"event": "first-unknown"},
        )
        order.payment_deadline = timezone.now() - timedelta(seconds=1)
        order.save(update_fields=["payment_deadline"])
        Reservation.objects.filter(order=order).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-final-failure",
            reference="provider-ref",
            result="failure",
            payload={"event": "final-failure"},
        )
        release_order_reservations(order, "Idempotent repeated release")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 0)
        self.assertEqual(
            Reservation.objects.get(order=order).state, Reservation.State.RELEASED
        )

    def test_direct_release_is_blocked_for_unknown_payment_even_after_timer(self):
        from apps.inventory.services.stock import (
            InsufficientStock,
            release_order_reservations,
        )

        order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="checkout-unknown-direct-release",
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-unknown-direct-release",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-direct-unknown",
            reference="provider-ref",
            result="unknown",
            payload={"event": "unknown"},
        )
        order.payment_deadline = timezone.now() - timedelta(seconds=1)
        order.save(update_fields=["payment_deadline"])
        Reservation.objects.filter(order=order).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(InsufficientStock):
            release_order_reservations(order, "Should not release unknown")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_manual_unpaid_cancellation_waits_for_reservation_expiry(self):
        from apps.orders.services.lifecycle import (
            InvalidOrderTransition,
            cancel_unpaid_order,
        )

        order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="checkout-manual-cancel",
        )
        PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.FAILED,
            gateway_reference="provider-ref",
            idempotency_key="payment-manual-cancel",
        )
        with self.assertRaises(InvalidOrderTransition):
            cancel_unpaid_order(
                order=order, reason="Customer requested cancellation", actor=self.user
            )
        order.payment_deadline = timezone.now() - timedelta(seconds=1)
        order.save(update_fields=["payment_deadline"])
        Reservation.objects.filter(order=order).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        cancel_unpaid_order(
            order=order, reason="Customer requested cancellation", actor=self.user
        )
        order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_mismatched_payment_reference_is_unknown_and_keeps_reservation(self):
        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-007"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-ref",
            idempotency_key="payment-005",
        )
        apply_verified_result(
            attempt_id=attempt.pk,
            event_key="event-wrong-ref",
            reference="other-ref",
            result="failure",
            payload={"event": "wrong-ref"},
        )
        self.stock.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.RECONCILE)
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_admin_resolution_can_authorize_late_verified_fulfillment(self):
        from apps.payments.models import PaymentException
        from apps.payments.services.resolution import resolve_payment_exception

        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-008"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.RECONCILE,
            gateway_reference="provider-ref",
            idempotency_key="payment-006",
        )
        Reservation.objects.filter(order=order).update(
            state=Reservation.State.RECONCILIATION
        )
        exception = PaymentException.objects.create(
            attempt=attempt,
            kind="reconciliation_timeout",
            description="Unknown after 24h",
        )
        resolve_payment_exception(
            exception_id=exception.pk,
            outcome="fulfill",
            reason="Provider dashboard independently confirms payment.",
            evidence_reference="provider-ref",
            actor=self.user,
        )
        order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PROCESSING)
        self.assertEqual(self.stock.physical_quantity, 3)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_admin_no_payment_resolution_releases_hold_and_expires_order(self):
        from datetime import timedelta

        from apps.payments.models import PaymentException
        from apps.payments.services.resolution import resolve_payment_exception

        order = create_order(
            user=self.user, address=self.address, idempotency_key="checkout-009"
        )
        order.payment_deadline = timezone.now() - timedelta(minutes=1)
        order.save(update_fields=["payment_deadline"])
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.RECONCILE,
            gateway_reference="provider-ref",
            idempotency_key="payment-007",
        )
        Reservation.objects.filter(order=order).update(
            state=Reservation.State.RECONCILIATION,
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        exception = PaymentException.objects.create(
            attempt=attempt,
            kind="reconciliation_timeout",
            description="Unknown after 24h",
        )
        resolve_payment_exception(
            exception_id=exception.pk,
            outcome="not_paid",
            reason="Provider confirms no debit.",
            evidence_reference="provider-ref",
            actor=self.user,
        )
        order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(order.status, Order.Status.EXPIRED)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_checkout_blocks_unacknowledged_price_change_and_uses_current_price_after_confirmation(
        self,
    ):
        from apps.orders.services.checkout import PriceChanged

        order = None
        self.variant.price_rial = 120000
        self.variant.save(update_fields=["price_rial"])
        with self.assertRaises(PriceChanged):
            create_order(
                user=self.user,
                address=self.address,
                idempotency_key="checkout-price-01",
            )
        order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="checkout-price-01",
            confirm_price_changes=True,
            confirmed_prices={str(self.variant.pk): 120000},
        )
        self.assertEqual(order.subtotal_rial, 240000)
        self.assertEqual(order.total_rial, 260000)
