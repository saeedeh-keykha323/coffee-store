import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, mobile=None, password=None, **extra_fields):
        if mobile:
            from .validators import normalize_iranian_mobile

            mobile = normalize_iranian_mobile(mobile)
        elif not extra_fields.get("is_staff"):
            raise ValueError("A mobile number is required for customer accounts.")

        user = self.model(mobile=mobile, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, mobile, password=None, **extra_fields):
        if not mobile:
            raise ValueError("Customer accounts must have a mobile number.")
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault(
            "is_active", bool(extra_fields.get("is_phone_verified", False))
        )
        return self._create_user(mobile, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        email = self.normalize_email(email or "").strip().lower()
        if not email:
            raise ValueError("A superuser must have an email address.")
        if self.filter(email__iexact=email, is_staff=True).exists():
            raise ValueError("A staff account with this email address already exists.")

        # Administrative accounts deliberately do not have a mobile number.
        extra_fields.pop("mobile", None)
        extra_fields["email"] = email
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError(
                "A superuser must have is_staff=True and is_superuser=True."
            )

        return self._create_user(None, password, **extra_fields)


class User(AbstractUser):
    username = None
    public_id = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False, db_index=True
    )
    mobile = models.CharField(max_length=16, unique=True, null=True, blank=True)
    email = models.EmailField(blank=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    is_phone_verified = models.BooleanField(default=False)

    # Keep the customer's identifier unchanged. The admin login form and the
    # overridden createsuperuser command use email for staff accounts.
    USERNAME_FIELD = "mobile"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(is_staff=True) & ~Q(email=""),
                name="unique_staff_email_ci",
            ),
        ]

    def __str__(self):
        return self.mobile or self.email or str(self.pk)


class Address(models.Model):
    public_id = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False, db_index=True
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    recipient_name = models.CharField(max_length=160)
    recipient_mobile = models.CharField(max_length=16)
    province = models.CharField(max_length=80)
    city = models.CharField(max_length=80)
    postal_code = models.CharField(max_length=10)
    full_address = models.TextField()
    building_number = models.CharField(max_length=30)
    unit = models.CharField(max_length=20, blank=True)
    delivery_note = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="one_default_address_per_user",
            )
        ]


class OTPChallenge(models.Model):
    class Purpose(models.TextChoices):
        REGISTRATION = "registration"
        PASSWORD_RECOVERY = "password_recovery"

    mobile = models.CharField(max_length=16)
    purpose = models.CharField(max_length=24, choices=Purpose.choices)
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)
    source_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [
            models.Index(
                fields=["mobile", "purpose", "created_at"],
                name="accounts_ot_mobile_9b3b2d_idx",
            ),
            models.Index(
                fields=["source_ip", "created_at"], name="accounts_otp_ip_created_idx"
            ),
        ]

    @property
    def is_valid(self):
        return (
            self.consumed_at is None
            and self.expires_at > timezone.now()
            and self.attempts < 5
        )


class RecoveryGrant(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="recovery_grants"
    )
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
