from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import OTPChallenge, RecoveryGrant, User
from apps.accounts.tasks import cleanup_expired_auth_artifacts


class AuthArtifactCleanupTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.user = User.objects.create_user(
            mobile="+989123333333",
            password="StrongPassword!123",
            is_active=True,
            is_phone_verified=True,
        )

    def test_cleanup_removes_only_expired_or_consumed_records_after_retention(self):
        old_otp = OTPChallenge.objects.create(
            mobile=self.user.mobile,
            purpose=OTPChallenge.Purpose.REGISTRATION,
            code_hash="hmac-digest",
            expires_at=self.now - timedelta(days=366),
        )
        OTPChallenge.objects.filter(pk=old_otp.pk).update(
            created_at=self.now - timedelta(days=366)
        )

        recent_expired_otp = OTPChallenge.objects.create(
            mobile=self.user.mobile,
            purpose=OTPChallenge.Purpose.REGISTRATION,
            code_hash="hmac-digest",
            expires_at=self.now - timedelta(days=31),
        )
        OTPChallenge.objects.filter(pk=recent_expired_otp.pk).update(
            created_at=self.now - timedelta(days=31)
        )

        active_otp = OTPChallenge.objects.create(
            mobile=self.user.mobile,
            purpose=OTPChallenge.Purpose.PASSWORD_RECOVERY,
            code_hash="hmac-digest",
            expires_at=self.now + timedelta(days=1),
        )
        OTPChallenge.objects.filter(pk=active_otp.pk).update(
            created_at=self.now - timedelta(days=400)
        )

        expired_grant = RecoveryGrant.objects.create(
            user=self.user,
            token_hash="expired-grant-digest",
            expires_at=self.now - timedelta(days=31),
        )
        RecoveryGrant.objects.filter(pk=expired_grant.pk).update(
            created_at=self.now - timedelta(days=31)
        )
        active_grant = RecoveryGrant.objects.create(
            user=self.user,
            token_hash="active-grant-digest",
            expires_at=self.now + timedelta(days=1),
        )
        RecoveryGrant.objects.filter(pk=active_grant.pk).update(
            created_at=self.now - timedelta(days=40)
        )

        cleanup_expired_auth_artifacts.run()

        self.assertFalse(OTPChallenge.objects.filter(pk=old_otp.pk).exists())
        self.assertTrue(OTPChallenge.objects.filter(pk=recent_expired_otp.pk).exists())
        self.assertTrue(OTPChallenge.objects.filter(pk=active_otp.pk).exists())
        self.assertFalse(RecoveryGrant.objects.filter(pk=expired_grant.pk).exists())
        self.assertTrue(RecoveryGrant.objects.filter(pk=active_grant.pk).exists())
