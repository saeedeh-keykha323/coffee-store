from django import forms
from django.contrib import admin
from django.db import transaction

from apps.shipping.models import Shipment, ShippingConfiguration, StoreContactSettings
from apps.shipping.services.configuration import set_shipping_fee
from common.money import validate_rial_amount


class ShippingConfigurationForm(forms.ModelForm):
    class Meta:
        model = ShippingConfiguration
        fields = ("fee_rial",)

    def clean_fee_rial(self):
        try:
            return validate_rial_amount(self.cleaned_data["fee_rial"])
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc


@admin.register(ShippingConfiguration)
class ShippingConfigurationAdmin(admin.ModelAdmin):
    form = ShippingConfigurationForm
    list_display = ("fee_rial", "is_configured", "updated_at")
    readonly_fields = ("updated_at",)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_configured=True)

    def has_add_permission(self, request):
        return (
            super().has_add_permission(request)
            and not ShippingConfiguration.objects.filter(is_configured=True).exists()
        )

    def has_delete_permission(self, request, obj=None):
        return False

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        # Use the same race-safe service as non-admin writes; the partial unique
        # constraint remains the database-level invariant.
        saved = set_shipping_fee(fee_rial=obj.fee_rial)
        obj.pk = saved.pk
        obj.fee_rial = saved.fee_rial
        obj.is_configured = True
        obj.updated_at = saved.updated_at


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "carrier_name",
        "tracking_code",
        "shipped_at",
        "delivered_at",
    )
    search_fields = ("order__order_number", "tracking_code")


@admin.register(StoreContactSettings)
class StoreContactSettingsAdmin(admin.ModelAdmin):
    list_display = ("phone", "email", "updated_at")
    readonly_fields = ("singleton_key", "updated_at")

    def has_add_permission(self, request):
        return (
            super().has_add_permission(request)
            and not StoreContactSettings.objects.exists()
        )
