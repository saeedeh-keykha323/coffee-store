from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.accounts.models import Address, User
from apps.accounts.validators import normalize_iranian_mobile
from common.domain_rules import normalize_digits


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    mobile = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_mobile(self, value):
        try:
            value = normalize_iranian_mobile(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))
        if User.objects.filter(mobile=value, is_phone_verified=True).exists():
            raise serializers.ValidationError("این شماره قبلاً ثبت شده است.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value


class AddressSerializer(serializers.ModelSerializer):
    def validate_recipient_mobile(self, value):
        try:
            return normalize_iranian_mobile(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    class Meta:
        model = Address
        fields = [
            "public_id",
            "recipient_name",
            "recipient_mobile",
            "province",
            "city",
            "postal_code",
            "full_address",
            "building_number",
            "unit",
            "delivery_note",
            "is_default",
            "created_at",
        ]
        read_only_fields = ["public_id", "created_at"]

    def validate_postal_code(self, v):
        v = normalize_digits(v)
        if not v.isascii() or not v.isdigit() or len(v) != 10:
            raise serializers.ValidationError("کد پستی باید ۱۰ رقم باشد.")
        return v


class ProfileSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)


class OTPResendSerializer(serializers.Serializer):
    challenge_id = serializers.IntegerField(min_value=1)


class LoginSerializer(serializers.Serializer):
    mobile = serializers.CharField(max_length=32)
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class OTPVerifySerializer(serializers.Serializer):
    challenge_id = serializers.IntegerField(min_value=1)
    code = serializers.CharField(min_length=6, max_length=6, trim_whitespace=False)


class PasswordRecoveryStartSerializer(serializers.Serializer):
    mobile = serializers.CharField(max_length=32)


class PasswordRecoveryVerifySerializer(serializers.Serializer):
    mobile = serializers.CharField(max_length=32)
    code = serializers.CharField(min_length=6, max_length=6, trim_whitespace=False)


class PasswordRecoveryCompleteSerializer(serializers.Serializer):
    recovery_token = serializers.CharField(max_length=256, trim_whitespace=False)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
