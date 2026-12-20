from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserChangeForm,
    UserCreationForm,
)
from django.db import transaction

from apps.accounts.models import Address, OTPChallenge, RecoveryGrant
from apps.accounts.validators import normalize_iranian_mobile
from common.domain_rules import normalize_digits

User = get_user_model()


class AdminEmailAuthenticationForm(AuthenticationForm):
    """Django Admin login form whose visible credential is an email address."""

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"] = forms.EmailField(
            label="Email address",
            max_length=254,
            widget=forms.EmailInput(
                attrs={
                    "autofocus": True,
                    "autocomplete": "email",
                }
            ),
        )


admin.site.login_form = AdminEmailAuthenticationForm


class MobileUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("mobile",)

    def clean_mobile(self):
        try:
            return normalize_iranian_mobile(self.cleaned_data["mobile"])
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc


class MobileUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"

    def clean_mobile(self):
        mobile = self.cleaned_data.get("mobile")
        is_staff = self.cleaned_data.get(
            "is_staff", bool(self.instance and self.instance.is_staff)
        )
        if not mobile:
            if is_staff:
                return None
            raise forms.ValidationError("Customer accounts must have a mobile number.")
        try:
            return normalize_iranian_mobile(mobile)
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        is_staff = self.cleaned_data.get(
            "is_staff", bool(self.instance and self.instance.is_staff)
        )
        if is_staff:
            if not email:
                raise forms.ValidationError(
                    "Staff accounts must have an email address."
                )
            duplicate = User.objects.filter(email__iexact=email, is_staff=True).exclude(
                pk=self.instance.pk
            )
            if duplicate.exists():
                raise forms.ValidationError(
                    "A staff account with this email already exists."
                )
        return email


class AddressAdminForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = "__all__"

    def clean_recipient_mobile(self):
        try:
            return normalize_iranian_mobile(self.cleaned_data["recipient_mobile"])
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc

    def clean_postal_code(self):
        value = normalize_digits(self.cleaned_data["postal_code"])
        if not value.isascii() or not value.isdigit() or len(value) != 10:
            raise forms.ValidationError("Postal code must contain exactly 10 digits.")
        return value


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = MobileUserChangeForm
    add_form = MobileUserCreationForm
    ordering = ("email",)
    list_display = (
        "email",
        "mobile",
        "first_name",
        "last_name",
        "is_phone_verified",
        "is_staff",
        "is_active",
    )
    search_fields = ("email", "mobile", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "mobile", "password")}),
        (
            "Personal info",
            {"fields": ("first_name", "last_name", "public_id", "is_phone_verified")},
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("mobile", "password1", "password2")}),
    )
    readonly_fields = ("public_id",)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    form = AddressAdminForm
    list_display = (
        "recipient_name",
        "recipient_mobile",
        "province",
        "city",
        "is_default",
    )
    search_fields = ("recipient_name", "recipient_mobile", "city", "postal_code")
    readonly_fields = ("public_id", "created_at")

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        User.objects.select_for_update().get(pk=obj.user_id)
        if obj.is_default:
            Address.objects.filter(user_id=obj.user_id).exclude(pk=obj.pk).update(
                is_default=False
            )
        super().save_model(request, obj, form, change)


@admin.register(OTPChallenge)
class OTPChallengeAdmin(admin.ModelAdmin):
    list_display = ("mobile", "purpose", "expires_at", "attempts", "consumed_at")
    readonly_fields = tuple(
        field.name for field in OTPChallenge._meta.fields if field.name != "code_hash"
    )
    exclude = ("code_hash",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RecoveryGrant)
class RecoveryGrantAdmin(admin.ModelAdmin):
    list_display = ("user", "expires_at", "consumed_at", "created_at")
    readonly_fields = tuple(
        field.name for field in RecoveryGrant._meta.fields if field.name != "token_hash"
    )
    exclude = ("token_hash",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
