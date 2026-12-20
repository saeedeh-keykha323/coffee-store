from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.accounts.models import OTPChallenge
from apps.accounts.services.otp import issue_otp


class OTPTaskPayloadTests(TestCase):
    @override_settings(DEBUG=False, SMS_ADAPTER="provider", SMS_ADAPTER_CLASS="")
    @patch("apps.accounts.services.otp.ensure_sms_available")
    @patch("apps.accounts.tasks.send_otp_sms.apply_async")
    def test_broker_receives_challenge_identifier_not_otp_or_mobile(
        self, enqueue, ensure_available
    ):
        ensure_available.return_value = object()
        with self.captureOnCommitCallbacks(execute=True):
            challenge = issue_otp(
                "+989121234567", OTPChallenge.Purpose.REGISTRATION, "192.0.2.1"
            )

        enqueue.assert_called_once()
        args = enqueue.call_args.kwargs["args"]
        self.assertEqual(args, [challenge.pk])
        self.assertNotIn(challenge.mobile, repr(enqueue.call_args))
        self.assertNotIn(challenge.code_hash, repr(enqueue.call_args))
