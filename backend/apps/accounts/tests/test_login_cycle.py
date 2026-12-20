from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User


class LoginCycleTests(TestCase):
    def test_login_logout_login_with_same_credentials(self):
        User.objects.create_user(
            mobile="09121234567",
            password="CoffeeExample!123",
            is_active=True,
            is_phone_verified=True,
        )
        client = APIClient()
        credentials = {"mobile": "09121234567", "password": "CoffeeExample!123"}
        first = client.post("/api/v1/auth/login/", credentials, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(
            client.post("/api/v1/auth/logout/", {}, format="json").status_code, 204
        )
        second = client.post("/api/v1/auth/login/", credentials, format="json")
        self.assertEqual(second.status_code, 200)
        self.assertIn("access", second.data)
