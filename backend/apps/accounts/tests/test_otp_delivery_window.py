from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import OTPChallenge
from apps.accounts.services.otp import _digest
from apps.accounts.tasks import send_otp_sms


class OTPDeliveryWindowTests(TestCase):
    @patch("apps.accounts.tasks.otp.sms_adapter")
    @patch("apps.accounts.tasks.otp.secrets.randbelow", return_value=123456)
    def test_code_gets_full_two_minute_lifetime_when_worker_delivers(
        self, _randbelow, adapter_factory
    ):
        now = timezone.now()
        challenge = OTPChallenge.objects.create(
            mobile="+989121234567",
            purpose=OTPChallenge.Purpose.REGISTRATION,
            code_hash=_digest("not-a-real-otp"),
            expires_at=now + timedelta(seconds=30),
            source_ip="192.0.2.10",
        )

        adapter_factory.return_value.send.return_value = None
        send_otp_sms.run(challenge.pk)

        challenge.refresh_from_db()
        self.assertGreaterEqual(
            challenge.expires_at, timezone.now() + timedelta(minutes=1, seconds=59)
        )
        adapter_factory.return_value.send.assert_called_once_with(
            challenge.mobile, "123456"
        )
