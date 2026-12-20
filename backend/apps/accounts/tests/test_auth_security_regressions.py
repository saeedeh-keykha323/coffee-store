from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIRequestFactory

from apps.accounts.serializers import (
    LoginSerializer,
    PasswordRecoveryCompleteSerializer,
    RegisterSerializer,
)
from apps.accounts.views import _source_ip


class PasswordWhitespaceTests(SimpleTestCase):
    def test_registration_password_preserves_leading_and_trailing_spaces(self):
        serializer = RegisterSerializer(
            data={"mobile": "09123456789", "password": "  long secure password  "}
        )
        # Avoid querying the user table: this test targets DRF field normalization.
        self.assertFalse(serializer.fields["password"].trim_whitespace)

    def test_login_and_recovery_password_fields_preserve_whitespace(self):
        login = LoginSerializer()
        recovery = PasswordRecoveryCompleteSerializer()
        self.assertFalse(login.fields["password"].trim_whitespace)
        self.assertFalse(recovery.fields["password"].trim_whitespace)


class TrustedProxyIPTests(SimpleTestCase):
    @override_settings(TRUSTED_PROXY_IPS=["10.0.0.0/8"])
    def test_untrusted_forwarded_headers_are_ignored(self):
        request = RequestFactory().post(
            "/", HTTP_X_REAL_IP="198.51.100.20", HTTP_X_FORWARDED_FOR="198.51.100.20"
        )
        request.META["REMOTE_ADDR"] = "203.0.113.9"
        self.assertEqual(_source_ip(request), "203.0.113.9")

    @override_settings(TRUSTED_PROXY_IPS=["10.0.0.0/8"])
    def test_trusted_proxy_real_ip_is_used(self):
        request = RequestFactory().post("/", HTTP_X_REAL_IP="198.51.100.20")
        request.META["REMOTE_ADDR"] = "10.0.0.4"
        self.assertEqual(_source_ip(request), "198.51.100.20")


class UserActivationDefaultsTests(TestCase):
    def test_unverified_users_are_inactive_by_default(self):
        from apps.accounts.models import User

        user = User.objects.create_user(
            mobile="09123456789", password="StrongPassword!123"
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_phone_verified)

    def test_verified_users_are_active_by_default(self):
        from apps.accounts.models import User

        user = User.objects.create_user(
            mobile="09123456788",
            password="StrongPassword!123",
            is_phone_verified=True,
        )
        self.assertTrue(user.is_active)
