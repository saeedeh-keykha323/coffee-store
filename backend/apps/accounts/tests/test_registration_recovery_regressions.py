"""Regression tests for registration and password-recovery security boundaries."""

import hashlib
import hmac
import secrets
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import RecoveryGrant, User


@override_settings(DEBUG=True, SMS_ADAPTER="console", SMS_ADAPTER_CLASS="")
class PendingRegistrationCredentialTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_new_registration_request_replaces_password_on_pending_account(self):
        first_registration = self.client.post(
            "/api/v1/auth/register/",
            {"mobile": "09121234567", "password": "AttackerPassword!123"},
            format="json",
        )
        self.assertEqual(first_registration.status_code, 202)

        # The OTP resend cooldown is 60 seconds. Advance only the OTP service
        # clock to model the victim retrying after that cooldown.
        next_issuance_time = timezone.now() + timedelta(seconds=61)
        with patch(
            "apps.accounts.services.otp.timezone.now", return_value=next_issuance_time
        ):
            registration = self.client.post(
                "/api/v1/auth/register/",
                {"mobile": "09121234567", "password": "VictimPassword!123"},
                format="json",
            )
        self.assertEqual(registration.status_code, 202)

        stale_verification = self.client.post(
            "/api/v1/auth/otp/verify/",
            {
                "challenge_id": first_registration.data["challenge_id"],
                "code": first_registration.data["development_otp"],
            },
            format="json",
        )
        self.assertEqual(stale_verification.status_code, 400)

        verification = self.client.post(
            "/api/v1/auth/otp/verify/",
            {
                "challenge_id": registration.data["challenge_id"],
                "code": registration.data["development_otp"],
            },
            format="json",
        )
        self.assertEqual(verification.status_code, 200)

        victim_login = self.client.post(
            "/api/v1/auth/login/",
            {"mobile": "09121234567", "password": "VictimPassword!123"},
            format="json",
        )
        attacker_login = self.client.post(
            "/api/v1/auth/login/",
            {"mobile": "09121234567", "password": "AttackerPassword!123"},
            format="json",
        )

        self.assertEqual(victim_login.status_code, 200)
        self.assertEqual(attacker_login.status_code, 400)


@override_settings(DEBUG=True, SMS_ADAPTER="console", SMS_ADAPTER_CLASS="")
class RecoveryGrantInvalidationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            mobile="+989121234568",
            password="OriginalPassword!123",
            is_active=True,
            is_phone_verified=True,
        )

    def _create_grant(self):
        raw_token = secrets.token_urlsafe(32)
        token_hash = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            raw_token.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        RecoveryGrant.objects.create(
            user=self.user,
            token_hash=token_hash,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        return raw_token

    def test_completing_one_grant_invalidates_all_other_active_grants(self):
        first_token = self._create_grant()
        second_token = self._create_grant()

        completed = self.client.post(
            "/api/v1/auth/password-recovery/complete/",
            {"recovery_token": first_token, "password": "FirstNewPassword!123"},
            format="json",
        )
        self.assertEqual(completed.status_code, 200)

        self.assertFalse(
            RecoveryGrant.objects.filter(
                user=self.user,
                consumed_at__isnull=True,
                expires_at__gt=timezone.now(),
            ).exists()
        )

        replay_with_other_grant = self.client.post(
            "/api/v1/auth/password-recovery/complete/",
            {"recovery_token": second_token, "password": "SecondNewPassword!123"},
            format="json",
        )
        self.assertEqual(replay_with_other_grant.status_code, 400)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("FirstNewPassword!123"))
        self.assertFalse(self.user.check_password("SecondNewPassword!123"))
