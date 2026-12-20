from django.test import TestCase, override_settings
from rest_framework.test import APIClient


@override_settings(
    DEBUG=False,
    SMS_ADAPTER="disabled",
    REST_FRAMEWORK={
        "DEFAULT_THROTTLE_CLASSES": [],
        "DEFAULT_THROTTLE_RATES": {},
    },
)
class PublicAuthCSRFSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)

    def test_registration_rejects_missing_csrf_token(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            {"mobile": "09123456789", "password": "StrongPassword!123"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_password_recovery_start_rejects_missing_csrf_token(self):
        response = self.client.post(
            "/api/v1/auth/password-recovery/",
            {"mobile": "09123456789"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_valid_csrf_token_allows_request_to_reach_sms_configuration_check(self):
        token_response = self.client.get("/api/v1/auth/csrf/")
        csrf = token_response.data["csrfToken"]
        response = self.client.post(
            "/api/v1/auth/register/",
            {"mobile": "09123456789", "password": "StrongPassword!123"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 503)


class LogoutCSRFSecurityTests(TestCase):
    def setUp(self):
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from rest_framework_simplejwt.tokens import RefreshToken

        self.client = APIClient(enforce_csrf_checks=True)
        self.user = get_user_model().objects.create_user(
            mobile="+989121234567",
            password="StrongPassword!123",
            is_active=True,
            is_phone_verified=True,
        )
        self.refresh = RefreshToken.for_user(self.user)
        self.cookie_name = settings.REFRESH_COOKIE_NAME

    def test_logout_revokes_cookie_without_requiring_a_customer_access_token(self):
        token_response = self.client.get("/api/v1/auth/csrf/")
        self.client.cookies[self.cookie_name] = str(self.refresh)
        response = self.client.post(
            "/api/v1/auth/logout/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=token_response.data["csrfToken"],
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.cookies[self.cookie_name]["max-age"], 0)

    def test_logout_rejects_missing_csrf_token(self):
        self.client.cookies[self.cookie_name] = str(self.refresh)
        response = self.client.post("/api/v1/auth/logout/", {}, format="json")
        self.assertEqual(response.status_code, 403)
