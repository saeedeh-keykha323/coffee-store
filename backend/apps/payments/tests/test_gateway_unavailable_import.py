from django.test import SimpleTestCase

from apps.payments import views
from apps.payments.services.gateway import GatewayUnavailable


class GatewayUnavailableImportTests(SimpleTestCase):
    def test_view_module_imports_gateway_unavailable_exception(self):
        self.assertIs(views.GatewayUnavailable, GatewayUnavailable)


class PaymentInputSerializerTests(SimpleTestCase):
    def test_malformed_order_identifier_is_rejected(self):
        from apps.payments.serializers import PaymentInitiateSerializer

        serializer = PaymentInitiateSerializer(data={"order_number": ["bad"]})
        self.assertFalse(serializer.is_valid())

    def test_callback_identifiers_are_bounded_and_required(self):
        from apps.payments.serializers import PaymentCallbackSerializer

        serializer = PaymentCallbackSerializer(
            data={"reference": "ref", "event_id": ""}
        )
        self.assertFalse(serializer.is_valid())


from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.models import User
from apps.orders.models import Order
from apps.payments.views import PaymentInitiateView


class GatewayUnavailableApiResponseTests(TestCase):
    def test_gateway_unavailable_returns_controlled_503(self):
        user = User.objects.create_user(
            mobile="+989122222222",
            password="StrongPassword!123",
            is_active=True,
            is_phone_verified=True,
        )
        order = Order.objects.create(
            user=user,
            subtotal_rial=0,
            shipping_rial=0,
            total_rial=0,
            address_snapshot={},
            idempotency_key="gateway-unavailable-checkout",
            payment_deadline=timezone.now() + timedelta(minutes=15),
        )
        request = APIRequestFactory().post(
            "/api/v1/payments/initiate/",
            {"order_number": order.order_number},
            format="json",
            HTTP_IDEMPOTENCY_KEY="gateway-unavailable-key",
        )
        force_authenticate(request, user=user)
        with patch(
            "apps.payments.views.initiate_payment",
            side_effect=GatewayUnavailable("No gateway configured"),
        ):
            response = PaymentInitiateView.as_view()(request)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["error"]["code"], "payment_unavailable")
