from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient


@override_settings(
    DEBUG=False,
    REST_FRAMEWORK={"DEFAULT_THROTTLE_CLASSES": [], "DEFAULT_THROTTLE_RATES": {}},
)
class PaymentCallbackSecurityTests(SimpleTestCase):
    def test_callback_authentication_precedes_gateway_reference_lookup(self):
        adapter = Mock()
        adapter.authenticate_callback.return_value = False
        client = APIClient()

        with patch("apps.payments.views.gateway", return_value=adapter):
            response = client.post(
                reverse("payment-callback"),
                {"reference": "not-a-real-reference", "event_id": "event-1"},
                format="json",
            )

        self.assertEqual(response.status_code, 403)
        adapter.verify.assert_not_called()
