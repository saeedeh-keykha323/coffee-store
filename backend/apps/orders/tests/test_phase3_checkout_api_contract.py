from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.models import Address, User
from apps.orders.views import CheckoutView


class CheckoutAPIViewContractTests(TestCase):
    def test_api_passes_the_validated_cart_fingerprint_to_checkout_service(self):
        user = User.objects.create_user(
            mobile="+989121234567", password="SafePassword!123", is_phone_verified=True
        )
        address = Address.objects.create(
            user=user,
            recipient_name="Test Customer",
            recipient_mobile=user.mobile,
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            full_address="Test street",
            building_number="12",
        )
        fingerprint = "a" * 64
        request = APIRequestFactory().post(
            "/api/v1/checkout/",
            {
                "address_id": str(address.public_id),
                "cart_fingerprint": fingerprint,
                "confirm_price_changes": False,
                "confirmed_prices": {},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="checkout-contract-test",
        )
        force_authenticate(request, user=user)

        with (
            patch("apps.orders.views.create_order") as create_order,
            patch("apps.orders.views.OrderSerializer") as serializer,
        ):
            serializer.return_value.data = {"order_number": "CF-TEST"}
            response = CheckoutView.as_view()(request)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(create_order.call_args.kwargs["cart_fingerprint"], fingerprint)
        self.assertEqual(create_order.call_args.kwargs["user"], user)
