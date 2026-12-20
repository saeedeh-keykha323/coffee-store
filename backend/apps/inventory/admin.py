from django import forms
from django.contrib import admin, messages
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from apps.inventory.models import Reservation, Stock, StockMovement
from apps.inventory.services.stock import InsufficientStock, adjust_stock


class StockAdjustmentForm(forms.Form):
    delta = forms.IntegerField(
        help_text="Positive to add stock; negative to remove stock."
    )
    reason = forms.CharField(max_length=255)


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = (
        "variant",
        "physical_quantity",
        "reserved_quantity",
        "available_quantity",
        "adjustment_link",
        "updated_at",
    )
    readonly_fields = (
        "variant",
        "physical_quantity",
        "reserved_quantity",
        "updated_at",
    )

    def adjustment_link(self, obj):
        return format_html(
            '<a href="{}">Adjust stock</a>',
            reverse("admin:inventory_stock_adjust", args=[obj.pk]),
        )

    adjustment_link.short_description = "Audited adjustment"

    def get_urls(self):
        return [
            path(
                "<int:object_id>/adjust/",
                self.admin_site.admin_view(self.adjust_view),
                name="inventory_stock_adjust",
            )
        ] + super().get_urls()

    def adjust_view(self, request, object_id):
        stock = get_object_or_404(Stock.objects.select_related("variant"), pk=object_id)
        if not self.has_change_permission(request, stock):
            return HttpResponseForbidden("You do not have permission to adjust stock.")
        if request.method == "POST":
            form = StockAdjustmentForm(request.POST)
            if form.is_valid():
                try:
                    adjust_stock(
                        variant=stock.variant,
                        delta=form.cleaned_data["delta"],
                        reason=form.cleaned_data["reason"],
                        actor=request.user,
                    )
                    self.message_user(
                        request,
                        "Stock adjustment saved with audit record.",
                        messages.SUCCESS,
                    )
                    return redirect("admin:inventory_stock_changelist")
                except (ValueError, InsufficientStock) as exc:
                    form.add_error(None, str(exc))
        else:
            form = StockAdjustmentForm()
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "stock": stock,
            "form": form,
            "title": "Audited stock adjustment",
        }
        return TemplateResponse(request, "admin/inventory/stock/adjust.html", context)

    def save_model(self, request, obj, form, change):
        if change:
            raise ValueError(
                "Use audited stock adjustment; direct stock edits are prohibited."
            )
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("stock", "kind", "quantity", "reason", "actor", "created_at")
    readonly_fields = tuple(field.name for field in StockMovement._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("order", "stock", "quantity", "state", "expires_at")
    readonly_fields = tuple(field.name for field in Reservation._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
