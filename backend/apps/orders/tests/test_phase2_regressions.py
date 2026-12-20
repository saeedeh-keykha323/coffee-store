from datetime import timedelta

from django.conf import settings
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.payments.models import PaymentAttempt
from common.domain_rules import PAYMENT_RECONCILIATION_DELAYS_MINUTES


@override_settings(REFRESH_COOKIE_SECURE=False)
class RefreshTokenPublicIdentifierTests(TestCase):
    def test_refresh_resolves_public_uuid_claim_not_internal_primary_key(self):
        user = User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        refresh = RefreshToken.for_user(user)
        self.assertEqual(str(refresh["user_id"]), str(user.public_id))

        client = APIClient(enforce_csrf_checks=True)
        csrf_response = client.get("/api/v1/auth/csrf/")
        csrf = csrf_response.data["csrfToken"]
        client.cookies[settings.REFRESH_COOKIE_NAME] = str(refresh)
        response = client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_AUTHORIZATION="Bearer stale-or-invalid-access-token",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("access", response.data)
        self.assertIn(settings.REFRESH_COOKIE_NAME, response.cookies)


class ReconciliationScheduleTests(TestCase):
    def test_schedule_matches_approved_v11_policy(self):
        self.assertEqual(PAYMENT_RECONCILIATION_DELAYS_MINUTES, (0, 1, 5, 15, 30))

    def test_attempt_states_are_independent_from_order_states(self):
        self.assertEqual(PaymentAttempt.Status.RECONCILE, "reconciliation_required")


class InventoryReservationRegressionTests(TestCase):
    def setUp(self):
        from apps.accounts.models import Address
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.orders.services.checkout import create_order
        from apps.shipping.models import ShippingConfiguration

        self.user = User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        address = Address.objects.create(
            user=self.user,
            recipient_name="Buyer",
            recipient_mobile=self.user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Street",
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
        variant = ProductVariant.objects.create(
            product=product,
            sku="AR-250",
            title="250g",
            price_rial=100000,
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 5, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=2, price_at_add_rial=100000
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        self.order = create_order(
            user=self.user,
            address=address,
            idempotency_key="reservation-window-regression",
        )

    def test_checkout_idempotency_replays_same_payload_after_cart_is_cleared(self):
        from types import SimpleNamespace

        from apps.accounts.models import Address
        from apps.orders.services.checkout import _cart_fingerprint, create_order

        item = self.order.items.select_related("variant", "variant__product").first()
        cart_item_snapshot = SimpleNamespace(
            variant_id=item.variant_id,
            quantity=item.quantity,
            price_at_add_rial=item.unit_price_rial,
            variant=SimpleNamespace(
                price_rial=item.unit_price_rial,
                sku=item.sku,
                title=item.variant_title,
                product=SimpleNamespace(name=item.product_name),
            ),
        )
        fingerprint = _cart_fingerprint([cart_item_snapshot], self.order.shipping_rial)
        replay = create_order(
            user=self.user,
            address=Address.objects.get(user=self.user),
            idempotency_key="reservation-window-regression",
            cart_fingerprint=fingerprint,
        )
        self.assertEqual(replay.pk, self.order.pk)

    def test_checkout_idempotency_rejects_reuse_with_a_different_address(self):
        from apps.accounts.models import Address
        from apps.orders.services.checkout import CheckoutUnavailable, create_order

        other_address = Address.objects.create(
            user=self.user,
            recipient_name="Other",
            recipient_mobile=self.user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567891",
            full_address="Other Street",
            building_number="2",
        )
        with self.assertRaises(CheckoutUnavailable):
            create_order(
                user=self.user,
                address=other_address,
                idempotency_key="reservation-window-regression",
                cart_fingerprint="f" * 64,
            )

    def test_checkout_rejects_cart_changed_after_summary(self):
        from apps.accounts.models import Address
        from apps.cart.models import Cart, CartItem
        from apps.orders.services.checkout import (
            CheckoutUnavailable,
            checkout_summary,
            create_order,
        )

        cart, _ = Cart.objects.get_or_create(user=self.user)
        item = CartItem.objects.create(
            cart=cart,
            variant=self.order.items.first().variant,
            quantity=1,
            price_at_add_rial=100000,
        )
        summary = checkout_summary(user=self.user)
        item.quantity = 2
        item.save(update_fields=["quantity"])
        address = Address.objects.get(user=self.user)
        with self.assertRaises(CheckoutUnavailable):
            create_order(
                user=self.user,
                address=address,
                idempotency_key="stale-cart-fingerprint",
                cart_fingerprint=summary["cart_fingerprint"],
            )
        from apps.orders.models import Order

        self.assertFalse(
            Order.objects.filter(idempotency_key="stale-cart-fingerprint").exists()
        )

    def test_checkout_rejects_shipping_fee_changed_after_summary(self):
        from apps.accounts.models import Address
        from apps.cart.models import Cart, CartItem
        from apps.orders.models import Order
        from apps.orders.services.checkout import (
            CheckoutUnavailable,
            checkout_summary,
            create_order,
        )
        from apps.shipping.models import ShippingConfiguration

        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(
            cart=cart,
            variant=self.order.items.first().variant,
            quantity=1,
            price_at_add_rial=100000,
        )
        summary = checkout_summary(user=self.user)
        shipping = ShippingConfiguration.objects.order_by("-updated_at").first()
        shipping.fee_rial = 30000
        shipping.save(update_fields=["fee_rial"])
        with self.assertRaises(CheckoutUnavailable):
            create_order(
                user=self.user,
                address=Address.objects.get(user=self.user),
                idempotency_key="stale-shipping-fingerprint",
                cart_fingerprint=summary["cart_fingerprint"],
            )
        self.assertFalse(
            Order.objects.filter(idempotency_key="stale-shipping-fingerprint").exists()
        )

    def test_reservation_window_is_exactly_15_minutes_from_reservation(self):
        from apps.inventory.models import Reservation

        reservation = Reservation.objects.get(order=self.order)
        self.assertAlmostEqual(
            (reservation.expires_at - reservation.created_at).total_seconds(),
            900,
            delta=0.001,
        )

    def test_expiry_task_retains_stock_for_unknown_payment(self):
        from apps.inventory.models import Reservation
        from apps.inventory.tasks import release_expired_safe_reservations
        from apps.payments.models import PaymentAttempt

        self.order.payment_deadline = timezone.now() - timedelta(minutes=1)
        self.order.save(update_fields=["payment_deadline"])
        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.RECONCILE,
            idempotency_key="unknown-expiry-regression",
        )
        Reservation.objects.filter(order=self.order).update(
            state=Reservation.State.ACTIVE
        )

        from unittest.mock import patch

        with patch("apps.payments.tasks.reconcile_unknown_payments.delay"):
            result = release_expired_safe_reservations.run()
        self.stock.refresh_from_db()
        self.assertEqual(result["expired_orders"], 0)
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertTrue(
            Reservation.objects.filter(
                order=self.order, state=Reservation.State.RECONCILIATION
            ).exists()
        )

    def test_expired_awaiting_attempt_enters_reconciliation_queue(self):
        from apps.inventory.models import Reservation
        from apps.inventory.tasks import release_expired_safe_reservations
        from apps.payments.models import PaymentAttempt

        self.order.payment_deadline = timezone.now() - timedelta(minutes=1)
        self.order.save(update_fields=["payment_deadline"])
        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="gateway-ref",
            idempotency_key="awaiting-expiry-regression",
        )
        from unittest.mock import patch

        with patch(
            "apps.payments.tasks.reconcile_unknown_payments.delay"
        ) as enqueue_reconciliation:
            with self.captureOnCommitCallbacks(execute=True):
                release_expired_safe_reservations.run()
        enqueue_reconciliation.assert_called_once()
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.RECONCILE)
        self.assertIsNotNone(attempt.next_reconciliation_at)
        self.assertTrue(
            Reservation.objects.filter(
                order=self.order,
                state=Reservation.State.RECONCILIATION,
            ).exists()
        )

    def test_no_payment_attempt_does_not_expire_before_reservation_timer(self):
        from apps.inventory.models import Reservation
        from apps.inventory.tasks import release_expired_safe_reservations

        reservation = Reservation.objects.get(order=self.order)
        self.order.payment_deadline = timezone.now() - timedelta(minutes=1)
        self.order.save(update_fields=["payment_deadline"])
        reservation.expires_at = timezone.now() + timedelta(seconds=30)
        reservation.save(update_fields=["expires_at"])

        result = release_expired_safe_reservations.run()
        self.order.refresh_from_db()
        self.stock.refresh_from_db()
        reservation.refresh_from_db()
        self.assertEqual(result["expired_orders"], 0)
        self.assertEqual(self.order.status, self.order.Status.PENDING)
        self.assertEqual(self.stock.reserved_quantity, 2)
        self.assertEqual(reservation.state, Reservation.State.ACTIVE)

        reservation.expires_at = timezone.now() - timedelta(seconds=1)
        reservation.save(update_fields=["expires_at"])
        result = release_expired_safe_reservations.run()
        self.order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(result["expired_orders"], 1)
        self.assertEqual(self.order.status, self.order.Status.EXPIRED)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_reconciliation_retries_with_new_event_key_and_applies_later_success(self):
        from unittest.mock import patch

        from apps.payments.models import PaymentAttempt
        from apps.payments.tasks import reconcile_unknown_payments

        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.RECONCILE,
            gateway_reference="reconcile-ref",
            idempotency_key="reconciliation-sequence-regression",
            reconciliation_started_at=timezone.now(),
            next_reconciliation_at=timezone.now() - timedelta(seconds=1),
        )
        with patch(
            "apps.payments.tasks.reconciliation.lookup_payment", return_value="unknown"
        ):
            reconcile_unknown_payments.run()
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.RECONCILE)
        self.assertEqual(attempt.reconciliation_checks, 1)

        attempt.next_reconciliation_at = timezone.now() - timedelta(seconds=1)
        attempt.save(update_fields=["next_reconciliation_at"])
        with patch(
            "apps.payments.tasks.reconciliation.lookup_payment", return_value="success"
        ):
            reconcile_unknown_payments.run()
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.SUCCEEDED)
        self.assertEqual(self.order.status, self.order.Status.PROCESSING)
        self.assertEqual(self.stock.physical_quantity, 3)
        self.assertEqual(self.stock.reserved_quantity, 0)

    def test_sale_commit_rejects_missing_or_partial_reservation(self):
        from apps.inventory.models import Reservation
        from apps.inventory.services.stock import (
            InsufficientStock,
            commit_order_reservations,
        )

        Reservation.objects.filter(order=self.order).delete()
        with self.assertRaises(InsufficientStock):
            commit_order_reservations(self.order)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.physical_quantity, 5)
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_stock_release_rejects_missing_reservation_ledger(self):
        from apps.inventory.models import Reservation
        from apps.inventory.services.stock import (
            InsufficientStock,
            release_order_reservations,
        )

        Reservation.objects.filter(order=self.order).delete()
        with self.assertRaises(InsufficientStock):
            release_order_reservations(self.order, "Test missing reservation ledger")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.reserved_quantity, 2)

    def test_verified_success_with_broken_reservation_is_recorded_for_admin_review(
        self,
    ):
        from apps.inventory.models import Reservation
        from apps.payments.models import PaymentAttempt, PaymentException
        from apps.payments.services.payments import apply_verified_result

        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="verified-ref",
            idempotency_key="broken-reservation-payment",
        )
        Reservation.objects.filter(order=self.order).delete()
        result = apply_verified_result(
            attempt_id=attempt.pk,
            event_key="broken-reservation-success",
            reference="verified-ref",
            result="success",
            payload={"verified": True},
        )
        self.order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(result.status, PaymentAttempt.Status.SUCCEEDED)
        self.assertEqual(self.order.status, self.order.Status.PENDING)
        self.assertEqual(self.stock.physical_quantity, 5)
        self.assertTrue(PaymentException.objects.filter(attempt=attempt).exists())


class StoreContactRouteTests(TestCase):
    def test_store_contact_endpoint_is_routed(self):
        response = self.client.get("/api/v1/store/contact/")
        self.assertEqual(response.status_code, 200)


class PaymentCallbackServerVerificationTests(TestCase):
    def setUp(self):
        from apps.accounts.models import Address, User
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.orders.services.checkout import create_order
        from apps.shipping.models import ShippingConfiguration

        self.user = User.objects.create_user(
            mobile="09121234568",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        self.address = Address.objects.create(
            user=self.user,
            recipient_name="Buyer",
            recipient_mobile=self.user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Main Street",
            building_number="1",
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        category = Category.objects.create(name="Coffee", slug="coffee-callback")
        product = Product.objects.create(
            category=category,
            name="Arabica",
            slug="arabica-callback",
            product_type="coffee",
            description="Test coffee",
            is_active=True,
        )
        variant = ProductVariant.objects.create(
            product=product,
            sku="COF-CALLBACK",
            title="250g",
            price_rial=100000,
            is_active=True,
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 5, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=2, price_at_add_rial=100000
        )
        self.order = create_order(
            user=self.user, address=self.address, idempotency_key="callback-order-key"
        )

    def test_callback_uses_server_side_verification_and_is_idempotent(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from rest_framework.test import APIClient

        from apps.payments.models import PaymentAttempt, PaymentEvent

        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-reference-123",
            idempotency_key="callback-server-verify",
        )
        adapter = SimpleNamespace(
            authenticate_callback=Mock(return_value=True),
            verify=Mock(return_value="success"),
        )
        client = APIClient()
        payload = {
            "reference": "provider-reference-123",
            "event_id": "provider-event-123",
        }
        with patch("apps.payments.views.gateway", return_value=adapter):
            first = client.post("/api/v1/payments/callback/", payload, format="json")
            second = client.post("/api/v1/payments/callback/", payload, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        adapter.verify.assert_any_call("provider-reference-123", self.order.total_rial)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.SUCCEEDED)
        self.assertEqual(self.order.status, self.order.Status.PROCESSING)
        self.assertEqual(self.stock.physical_quantity, 3)
        self.assertEqual(self.stock.reserved_quantity, 0)
        self.assertEqual(PaymentEvent.objects.filter(attempt=attempt).count(), 1)

    def test_callback_rejects_missing_provider_authentication(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from rest_framework.test import APIClient

        from apps.payments.models import PaymentAttempt

        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-reference-unauth",
            idempotency_key="callback-unauthenticated",
        )
        adapter = SimpleNamespace(
            authenticate_callback=Mock(return_value=False),
            verify=Mock(return_value="success"),
        )
        with patch("apps.payments.views.gateway", return_value=adapter):
            response = APIClient().post(
                "/api/v1/payments/callback/",
                {
                    "reference": "provider-reference-unauth",
                    "event_id": "provider-event-unauth",
                },
                format="json",
            )
        self.assertEqual(response.status_code, 403)
        adapter.verify.assert_not_called()
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.AWAITING)

    def test_callback_does_not_trust_client_supplied_amount(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from rest_framework.test import APIClient

        from apps.payments.models import PaymentAttempt

        attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            gateway_reference="provider-reference-amount",
            idempotency_key="callback-amount-check",
        )
        adapter = SimpleNamespace(
            authenticate_callback=Mock(return_value=True),
            verify=Mock(return_value="failure"),
        )
        with patch("apps.payments.views.gateway", return_value=adapter):
            response = APIClient().post(
                "/api/v1/payments/callback/",
                {
                    "reference": "provider-reference-amount",
                    "event_id": "provider-event-amount",
                    "amount_rial": 1,
                },
                format="json",
            )
        self.assertEqual(response.status_code, 200)
        adapter.verify.assert_called_once_with(
            "provider-reference-amount", self.order.total_rial
        )
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.FAILED)


class PaymentInitiationUnknownOutcomeTests(TestCase):
    def test_unexpected_gateway_transport_error_is_reconciliation_not_rollback(self):
        from unittest.mock import patch

        from apps.accounts.models import Address
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Reservation, Stock
        from apps.orders.services.checkout import create_order
        from apps.payments.services.payments import initiate_payment
        from apps.shipping.models import ShippingConfiguration

        user = User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        address = Address.objects.create(
            user=user,
            recipient_name="Buyer",
            recipient_mobile=user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Street",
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
        variant = ProductVariant.objects.create(
            product=product,
            sku="AR-250-UNKNOWN",
            title="250g",
            price_rial=100000,
        )
        Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 5, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=user)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=1, price_at_add_rial=100000
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        order = create_order(
            user=user, address=address, idempotency_key="gateway-timeout-checkout"
        )

        class TimedOutGateway:
            def initiate(self, attempt):
                raise TimeoutError("transport timed out after request dispatch")

        with (
            patch(
                "apps.payments.services.payments.gateway",
                return_value=TimedOutGateway(),
            ),
            patch("apps.payments.tasks.reconcile_unknown_payments.delay"),
        ):
            attempt, redirect_url = initiate_payment(
                order=order,
                user=user,
                idempotency_key="gateway-timeout-payment",
            )

        self.assertIsNone(redirect_url)
        self.assertEqual(attempt.status, PaymentAttempt.Status.RECONCILE)
        self.assertTrue(
            Reservation.objects.filter(
                order=order,
                state=Reservation.State.RECONCILIATION,
            ).exists()
        )


class PaymentInitiationIdempotencyTests(TransactionTestCase):
    def test_duplicate_request_returns_same_gateway_redirect(self):
        from unittest.mock import Mock, patch

        from apps.accounts.models import Address
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.orders.services.checkout import create_order
        from apps.payments.services.gateway import InitiationResult
        from apps.payments.services.payments import initiate_payment
        from apps.shipping.models import ShippingConfiguration

        user = User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        address = Address.objects.create(
            user=user,
            recipient_name="Buyer",
            recipient_mobile=user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Street",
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
        variant = ProductVariant.objects.create(
            product=product,
            sku="AR-250-IDEMP",
            title="250g",
            price_rial=100000,
        )
        Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 5, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=user)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=1, price_at_add_rial=100000
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        order = create_order(
            user=user, address=address, idempotency_key="payment-idem-checkout"
        )
        adapter = Mock()
        adapter.initiate.return_value = InitiationResult(
            "gateway-ref", "https://gateway.example/pay/123"
        )
        from django.db import connection

        def initiate_outside_transaction(attempt):
            self.assertFalse(connection.in_atomic_block)
            return InitiationResult("gateway-ref", "https://gateway.example/pay/123")

        adapter.initiate.side_effect = initiate_outside_transaction

        with patch("apps.payments.services.payments.gateway", return_value=adapter):
            first, first_url = initiate_payment(
                order=order, user=user, idempotency_key="payment-idem-key"
            )
            second, second_url = initiate_payment(
                order=order, user=user, idempotency_key="payment-idem-key"
            )

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(first_url, "https://gateway.example/pay/123")
        self.assertEqual(second_url, first_url)
        adapter.initiate.assert_called_once()


@override_settings(DEBUG=True, SMS_ADAPTER="console", SMS_ADAPTER_CLASS="")
class OTPPolicyRegressionTests(TestCase):
    def test_otp_is_hmac_hashed_purpose_bound_and_single_use(self):
        from apps.accounts.models import OTPChallenge
        from apps.accounts.services.otp import issue_otp, verify_otp

        challenge = issue_otp("+989121234567", OTPChallenge.Purpose.REGISTRATION)
        code = challenge._debug_code
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())
        self.assertNotEqual(challenge.code_hash, code)
        self.assertTrue(
            verify_otp(challenge.pk, code, OTPChallenge.Purpose.REGISTRATION)
        )
        self.assertFalse(
            verify_otp(challenge.pk, code, OTPChallenge.Purpose.REGISTRATION)
        )

    def test_otp_is_purpose_bound_and_expires_after_two_minutes(self):
        from datetime import timedelta
        from unittest.mock import patch

        from apps.accounts.models import OTPChallenge
        from apps.accounts.services.otp import issue_otp, verify_otp

        challenge = issue_otp("+989121234571", OTPChallenge.Purpose.REGISTRATION)
        with self.assertRaises(OTPChallenge.DoesNotExist):
            verify_otp(
                challenge.pk,
                challenge._debug_code,
                OTPChallenge.Purpose.PASSWORD_RECOVERY,
            )
        self.assertAlmostEqual(
            (challenge.expires_at - challenge.created_at).total_seconds(),
            120,
            delta=0.000001,
        )
        with patch(
            "apps.accounts.services.otp.timezone.now",
            return_value=challenge.expires_at + timedelta(seconds=1),
        ):
            self.assertFalse(
                verify_otp(
                    challenge.pk,
                    challenge._debug_code,
                    OTPChallenge.Purpose.REGISTRATION,
                )
            )

    def test_otp_verification_accepts_persian_digits(self):
        from apps.accounts.models import OTPChallenge
        from apps.accounts.services.otp import issue_otp, verify_otp

        challenge = issue_otp("+989121234568", OTPChallenge.Purpose.PASSWORD_RECOVERY)
        persian_digits = "".join(chr(codepoint) for codepoint in range(0x06F0, 0x06FA))
        persian_code = challenge._debug_code.translate(
            str.maketrans("0123456789", persian_digits)
        )
        self.assertTrue(
            verify_otp(
                challenge.pk, persian_code, OTPChallenge.Purpose.PASSWORD_RECOVERY
            )
        )

    def test_five_invalid_attempts_start_a_full_fifteen_minute_lockout(self):
        from datetime import timedelta
        from unittest.mock import patch

        from django.utils import timezone

        from apps.accounts.models import OTPChallenge
        from apps.accounts.services.otp import OTPUnavailable, issue_otp, verify_otp

        challenge = issue_otp("+989121234570", OTPChallenge.Purpose.REGISTRATION)
        wrong_code = "000000" if challenge._debug_code != "000000" else "111111"
        for _ in range(5):
            self.assertFalse(
                verify_otp(challenge.pk, wrong_code, OTPChallenge.Purpose.REGISTRATION)
            )
        challenge.refresh_from_db()
        self.assertIsNotNone(challenge.locked_until)
        self.assertEqual(
            (challenge.locked_until - challenge.consumed_at).total_seconds(), 900
        )
        with self.assertRaises(OTPUnavailable):
            issue_otp("+989121234570", OTPChallenge.Purpose.REGISTRATION)
        with patch(
            "apps.accounts.services.otp.timezone.now",
            return_value=challenge.locked_until + timedelta(seconds=1),
        ):
            new_challenge = issue_otp(
                "+989121234570", OTPChallenge.Purpose.REGISTRATION
            )
        self.assertNotEqual(new_challenge.pk, challenge.pk)

    def test_resend_cooldown_is_enforced(self):
        from apps.accounts.models import OTPChallenge
        from apps.accounts.services.otp import OTPUnavailable, issue_otp

        issue_otp("+989121234569", OTPChallenge.Purpose.REGISTRATION)
        with self.assertRaises(OTPUnavailable):
            issue_otp("+989121234569", OTPChallenge.Purpose.REGISTRATION)


@override_settings(
    DEBUG=False,
    SMS_ADAPTER="disabled",
    SMS_ADAPTER_CLASS="apps.accounts.services.otp.DisabledSMSAdapter",
)
class PasswordRecoveryAvailabilityTests(TestCase):
    def test_unconfigured_sms_response_does_not_reveal_account_existence(self):
        User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        registered = self.client.post(
            "/api/v1/auth/password-recovery/",
            {"mobile": "09121234567"},
            format="json",
        )
        unregistered = self.client.post(
            "/api/v1/auth/password-recovery/",
            {"mobile": "09121234568"},
            format="json",
        )
        self.assertEqual(registered.status_code, 503)
        self.assertEqual(unregistered.status_code, 503)
        self.assertEqual(registered.data, unregistered.data)


class PaymentAttemptStateAuditTests(TestCase):
    def setUp(self):
        from apps.orders.models import Order
        from apps.payments.models import PaymentAttempt

        self.user = User.objects.create_user(
            mobile="+989121234567",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        self.order = Order.objects.create(
            user=self.user,
            subtotal_rial=0,
            shipping_rial=0,
            total_rial=0,
            address_snapshot={},
            idempotency_key="payment-state-order",
            payment_deadline=timezone.now() + timedelta(minutes=15),
        )
        self.attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=0,
            idempotency_key="payment-state-attempt",
        )

    def test_payment_transitions_are_validated_and_audited(self):
        from apps.payments.models import PaymentAttemptStatusHistory
        from apps.payments.services.state import (
            InvalidPaymentTransition,
            transition_payment_attempt,
        )

        with self.assertRaises(InvalidPaymentTransition):
            transition_payment_attempt(
                attempt=self.attempt,
                new_status="succeeded",
                reason="Invalid direct success",
            )
        attempt = transition_payment_attempt(
            attempt=self.attempt,
            new_status="initiation_pending",
            reason="Gateway initiation requested",
        )
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status="awaiting_customer",
            reason="Gateway returned redirect URL",
        )
        history = list(
            PaymentAttemptStatusHistory.objects.filter(attempt=attempt).order_by("pk")
        )
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0].previous_status, "created")
        self.assertEqual(history[0].new_status, "initiation_pending")
        self.assertEqual(history[1].previous_status, "initiation_pending")
        self.assertEqual(history[1].new_status, "awaiting_customer")

    def test_failed_attempt_can_only_be_overridden_by_audited_admin_resolution(self):
        from apps.payments.services.state import (
            InvalidPaymentTransition,
            transition_payment_attempt,
        )

        attempt = transition_payment_attempt(
            attempt=self.attempt,
            new_status="initiation_pending",
            reason="Initiation started",
        )
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status="failed",
            reason="Provider verified failure",
        )
        with self.assertRaises(InvalidPaymentTransition):
            transition_payment_attempt(
                attempt=attempt,
                new_status="succeeded",
                reason="Late success",
            )
        attempt = transition_payment_attempt(
            attempt=attempt,
            new_status="succeeded",
            reason="Administrator independently verified late payment",
            actor=self.user,
            allow_terminal_override=True,
        )
        self.assertEqual(attempt.status, "succeeded")


class CheckoutConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        from apps.accounts.models import Address, User
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.shipping.models import ShippingConfiguration

        self.users = [
            User.objects.create_user(
                mobile="09121234001",
                password="StrongPass!234",
                is_active=True,
                is_phone_verified=True,
            ),
            User.objects.create_user(
                mobile="09121234002",
                password="StrongPass!234",
                is_active=True,
                is_phone_verified=True,
            ),
        ]
        self.addresses = [
            Address.objects.create(
                user=user,
                recipient_name="Buyer",
                recipient_mobile=user.mobile,
                province="Tehran",
                city="Tehran",
                postal_code=f"12345678{index}0",
                full_address="Main Street",
                building_number="1",
            )
            for index, user in enumerate(self.users)
        ]
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        category = Category.objects.create(name="Coffee", slug="coffee-concurrency")
        product = Product.objects.create(
            category=category,
            name="Arabica",
            slug="arabica-concurrency",
            product_type="coffee",
            description="Test coffee",
            is_active=True,
        )
        self.variant = ProductVariant.objects.create(
            product=product,
            sku="COF-CONCURRENCY",
            title="250g",
            price_rial=100000,
            is_active=True,
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=self.variant,
            defaults={"physical_quantity": 1, "reserved_quantity": 0},
        )
        for user in self.users:
            cart, _ = Cart.objects.get_or_create(user=user)
            CartItem.objects.create(
                cart=cart, variant=self.variant, quantity=1, price_at_add_rial=100000
            )

    def _concurrent_checkout(self, user, address, key, fingerprint, barrier):
        from django.db import close_old_connections, connections

        from apps.inventory.services.stock import InsufficientStock
        from apps.orders.services.checkout import create_order

        close_old_connections()
        try:
            barrier.wait(timeout=10)
            order = create_order(
                user=user,
                address=address,
                idempotency_key=key,
                cart_fingerprint=fingerprint,
            )
            return ("created", order.pk)
        except InsufficientStock:
            return ("insufficient_stock", None)
        finally:
            connections.close_all()

    def test_concurrent_customers_cannot_oversell_the_last_unit(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        from apps.orders.models import Order
        from apps.orders.services.checkout import checkout_summary

        fingerprints = [
            checkout_summary(user=user)["cart_fingerprint"] for user in self.users
        ]
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(
                    self._concurrent_checkout,
                    user,
                    address,
                    f"concurrent-{index}",
                    fingerprints[index],
                    barrier,
                )
                for index, (user, address) in enumerate(zip(self.users, self.addresses))
            ]
            outcomes = [future.result(timeout=20) for future in futures]

        self.stock.refresh_from_db()
        self.assertCountEqual(
            [outcome[0] for outcome in outcomes], ["created", "insufficient_stock"]
        )
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(self.stock.reserved_quantity, 1)
        self.assertEqual(self.stock.available_quantity, 0)

    def test_concurrent_same_key_checkout_creates_one_order(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        from apps.inventory.models import Reservation
        from apps.orders.models import Order
        from apps.orders.services.checkout import checkout_summary

        user, address = self.users[0], self.addresses[0]
        fingerprint = checkout_summary(user=user)["cart_fingerprint"]
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(
                    self._concurrent_checkout,
                    user,
                    address,
                    "same-concurrent-key",
                    fingerprint,
                    barrier,
                )
                for _ in range(2)
            ]
            outcomes = [future.result(timeout=20) for future in futures]

        self.assertEqual(outcomes[0][1], outcomes[1][1])
        self.assertEqual(
            Order.objects.filter(
                user=user, idempotency_key="same-concurrent-key"
            ).count(),
            1,
        )
        self.assertEqual(Reservation.objects.filter(order_id=outcomes[0][1]).count(), 1)


class PaymentReconciliationConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        from apps.accounts.models import Address, User
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.orders.services.checkout import create_order
        from apps.payments.models import PaymentAttempt
        from apps.shipping.models import ShippingConfiguration

        self.user = User.objects.create_user(
            mobile="09121234999",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        self.address = Address.objects.create(
            user=self.user,
            recipient_name="Buyer",
            recipient_mobile=self.user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Main Street",
            building_number="1",
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        category = Category.objects.create(
            name="Coffee", slug="coffee-reconcile-concurrency"
        )
        product = Product.objects.create(
            category=category,
            name="Arabica",
            slug="arabica-reconcile-concurrency",
            product_type="coffee",
            description="Test coffee",
            is_active=True,
        )
        variant = ProductVariant.objects.create(
            product=product,
            sku="COF-RECONCILE-CONCURRENCY",
            title="250g",
            price_rial=100000,
            is_active=True,
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 2, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=1, price_at_add_rial=100000
        )
        self.order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="reconcile-concurrency-order",
        )
        self.attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.RECONCILE,
            gateway_reference="reconcile-concurrency-ref",
            idempotency_key="reconcile-concurrency-attempt",
            reconciliation_started_at=timezone.now(),
            next_reconciliation_at=timezone.now() - timedelta(seconds=1),
        )

    def test_concurrent_duplicate_success_callbacks_commit_inventory_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        from django.db import close_old_connections, connections

        from apps.inventory.models import StockMovement
        from apps.payments.services.payments import apply_verified_result

        PaymentAttempt.objects.filter(pk=self.attempt.pk).update(
            status=PaymentAttempt.Status.AWAITING,
            reconciliation_started_at=None,
            next_reconciliation_at=None,
        )
        barrier = Barrier(2)

        def apply_callback():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return apply_verified_result(
                    attempt_id=self.attempt.pk,
                    event_key="same-concurrent-success-event",
                    reference="reconcile-concurrency-ref",
                    result="success",
                    payload={"event": "same-success"},
                ).status
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = [
                future.result(timeout=20)
                for future in (
                    executor.submit(apply_callback),
                    executor.submit(apply_callback),
                )
            ]

        self.stock.refresh_from_db()
        self.assertEqual(
            outcomes, [PaymentAttempt.Status.SUCCEEDED, PaymentAttempt.Status.SUCCEEDED]
        )
        self.assertEqual(self.stock.physical_quantity, 1)
        self.assertEqual(self.stock.reserved_quantity, 0)
        self.assertEqual(
            StockMovement.objects.filter(
                stock=self.stock, kind=StockMovement.Kind.SOLD
            ).count(),
            1,
        )

    def test_overlapping_workers_claim_one_reconciliation_check(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from unittest.mock import Mock, patch

        from django.db import close_old_connections, connections

        from apps.inventory.models import Reservation
        from apps.payments.tasks import reconcile_unknown_payments

        barrier = Barrier(2)

        def run_worker():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return reconcile_unknown_payments.run()
            finally:
                connections.close_all()

        lookup = Mock(return_value="unknown")
        with patch("apps.payments.tasks.reconciliation.lookup_payment", lookup):
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(run_worker) for _ in range(2)]
                [future.result(timeout=20) for future in futures]

        self.attempt.refresh_from_db()
        self.stock.refresh_from_db()
        reservation = Reservation.objects.get(order=self.order)
        self.assertEqual(lookup.call_count, 1)
        self.assertEqual(self.attempt.reconciliation_checks, 1)
        self.assertEqual(reservation.state, Reservation.State.RECONCILIATION)
        self.assertEqual(self.stock.reserved_quantity, 1)


class DevelopmentPaymentOwnershipTests(TestCase):
    @override_settings(DEBUG=True)
    def test_customer_cannot_complete_another_customers_development_payment(self):
        from rest_framework.test import APIRequestFactory, force_authenticate

        from apps.accounts.models import Address, User
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.orders.services.checkout import create_order
        from apps.payments.models import PaymentAttempt
        from apps.payments.views import DevelopmentPaymentCompleteView
        from apps.shipping.models import ShippingConfiguration

        owner = User.objects.create_user(
            mobile="09121234111",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        other = User.objects.create_user(
            mobile="09121234112",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        address = Address.objects.create(
            user=owner,
            recipient_name="Owner",
            recipient_mobile=owner.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Main Street",
            building_number="1",
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        category = Category.objects.create(name="Coffee", slug="coffee-dev-owner")
        product = Product.objects.create(
            category=category,
            name="Arabica",
            slug="arabica-dev-owner",
            product_type="coffee",
            description="Test coffee",
            is_active=True,
        )
        variant = ProductVariant.objects.create(
            product=product,
            sku="COF-DEV-OWNER",
            title="250g",
            price_rial=100000,
            is_active=True,
        )
        Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 2, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=owner)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=1, price_at_add_rial=100000
        )
        order = create_order(
            user=owner, address=address, idempotency_key="dev-owner-order"
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            attempt_number=1,
            amount_rial=order.total_rial,
            status=PaymentAttempt.Status.AWAITING,
            idempotency_key="dev-owner-attempt",
        )

        request = APIRequestFactory().post(
            "/api/v1/payments/dev-complete/",
            {"attempt_id": attempt.pk, "outcome": "success"},
            format="json",
        )
        force_authenticate(request, user=other)
        response = DevelopmentPaymentCompleteView.as_view()(request)

        attempt.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(attempt.status, PaymentAttempt.Status.AWAITING)


@override_settings(DEBUG=True, SMS_ADAPTER="console", SMS_ADAPTER_CLASS="")
class AuthenticationWorkflowTests(TestCase):
    def test_registration_requires_otp_but_login_does_not(self):
        from apps.accounts.models import OTPChallenge, User

        registered = self.client.post(
            "/api/v1/auth/register/",
            {
                "mobile": "09121234567",
                "password": "StrongPass!234",
            },
            format="json",
        )
        print("REGISTRATION RESPONSE:", registered.status_code, registered.data)
        self.assertEqual(registered.status_code, 202)
        user = User.objects.get(mobile="+989121234567")
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_phone_verified)
        self.assertEqual(OTPChallenge.objects.filter(mobile=user.mobile).count(), 1)

        verified = self.client.post(
            "/api/v1/auth/otp/verify/",
            {
                "challenge_id": registered.data["challenge_id"],
                "code": registered.data["development_otp"],
            },
            format="json",
        )
        self.assertEqual(verified.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_phone_verified)

        login = self.client.post(
            "/api/v1/auth/login/",
            {
                "mobile": "09121234567",
                "password": "StrongPass!234",
            },
            format="json",
            REMOTE_ADDR="192.0.2.91",
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access", login.data)
        self.assertEqual(OTPChallenge.objects.filter(mobile=user.mobile).count(), 1)
        self.assertTrue(login.cookies["coffee_refresh"]["httponly"])

    def test_password_recovery_otp_consumes_grant_and_revokes_refresh_tokens(self):
        import hashlib
        import hmac

        from django.conf import settings
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
        from rest_framework_simplejwt.tokens import RefreshToken

        from apps.accounts.models import RecoveryGrant, User

        user = User.objects.create_user(
            mobile="+989121234568",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        old_refresh = RefreshToken.for_user(user)
        start = self.client.post(
            "/api/v1/auth/password-recovery/",
            {
                "mobile": "09121234568",
            },
            format="json",
        )
        self.assertEqual(start.status_code, 202)
        self.assertIn("development_otp", start.data)

        verified = self.client.post(
            "/api/v1/auth/password-recovery/verify/",
            {
                "mobile": "09121234568",
                "code": start.data["development_otp"],
            },
            format="json",
        )
        self.assertEqual(verified.status_code, 200)
        recovery_token = verified.data["recovery_token"]
        recovery_digest = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            recovery_token.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        self.assertTrue(
            RecoveryGrant.objects.filter(token_hash=recovery_digest).exists()
        )
        self.assertFalse(
            RecoveryGrant.objects.filter(token_hash=recovery_token).exists()
        )

        completed = self.client.post(
            "/api/v1/auth/password-recovery/complete/",
            {
                "recovery_token": recovery_token,
                "password": "NewStrongPass!234",
            },
            format="json",
        )
        self.assertEqual(completed.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("NewStrongPass!234"))
        self.assertTrue(
            BlacklistedToken.objects.filter(
                token__user=user, token__token=str(old_refresh)
            ).exists()
        )
        self.assertTrue(
            RecoveryGrant.objects.filter(user=user, consumed_at__isnull=False).exists()
        )
        replay = self.client.post(
            "/api/v1/auth/password-recovery/complete/",
            {
                "recovery_token": recovery_token,
                "password": "AnotherStrongPass!234",
            },
            format="json",
        )
        self.assertEqual(replay.status_code, 400)


class InventoryReleaseConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        from apps.accounts.models import Address, User
        from apps.cart.models import Cart, CartItem
        from apps.catalog.models import Category, Product, ProductVariant
        from apps.inventory.models import Stock
        from apps.orders.services.checkout import create_order
        from apps.payments.models import PaymentAttempt
        from apps.shipping.models import ShippingConfiguration

        self.user = User.objects.create_user(
            mobile="09121234888",
            password="StrongPass!234",
            is_active=True,
            is_phone_verified=True,
        )
        self.address = Address.objects.create(
            user=self.user,
            recipient_name="Buyer",
            recipient_mobile=self.user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Main Street",
            building_number="1",
        )
        ShippingConfiguration.objects.create(fee_rial=20000, is_configured=True)
        category = Category.objects.create(
            name="Coffee", slug="coffee-release-concurrency"
        )
        product = Product.objects.create(
            category=category,
            name="Arabica",
            slug="arabica-release-concurrency",
            product_type="coffee",
            description="Test coffee",
            is_active=True,
        )
        variant = ProductVariant.objects.create(
            product=product,
            sku="COF-RELEASE-CONCURRENCY",
            title="250g",
            price_rial=100000,
            is_active=True,
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=variant, defaults={"physical_quantity": 2, "reserved_quantity": 0}
        )
        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(
            cart=cart, variant=variant, quantity=1, price_at_add_rial=100000
        )
        self.order = create_order(
            user=self.user,
            address=self.address,
            idempotency_key="release-concurrency-order",
        )
        self.attempt = PaymentAttempt.objects.create(
            order=self.order,
            attempt_number=1,
            amount_rial=self.order.total_rial,
            status=PaymentAttempt.Status.FAILED,
            gateway_reference="release-concurrency-ref",
            idempotency_key="release-concurrency-attempt",
        )
        from apps.inventory.models import Reservation

        Reservation.objects.filter(order=self.order).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

    def test_concurrent_release_calls_create_one_release_movement(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        from django.db import close_old_connections, connections

        from apps.inventory.models import Reservation, StockMovement
        from apps.inventory.services.stock import release_order_reservations

        barrier = Barrier(2)

        def release():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                release_order_reservations(
                    self.order, "Concurrent terminal payment failure release"
                )
                return "released"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = [
                future.result(timeout=20)
                for future in [executor.submit(release) for _ in range(2)]
            ]

        self.stock.refresh_from_db()
        self.assertEqual(results, ["released", "released"])
        self.assertEqual(self.stock.reserved_quantity, 0)
        self.assertEqual(
            Reservation.objects.get(order=self.order).state, Reservation.State.RELEASED
        )
        self.assertEqual(
            StockMovement.objects.filter(
                stock=self.stock, kind=StockMovement.Kind.RELEASED
            ).count(),
            1,
        )
