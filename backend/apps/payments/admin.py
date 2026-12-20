from django import forms
from django.contrib import admin, messages
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from apps.inventory.services.stock import InsufficientStock
from apps.orders.services.lifecycle import InvalidOrderTransition
from apps.payments.models import (
    PaymentAttempt,
    PaymentAttemptStatusHistory,
    PaymentEvent,
    PaymentException,
)
from apps.payments.services.resolution import (
    PaymentResolutionError,
    resolve_payment_exception,
)
from apps.payments.services.state import InvalidPaymentTransition


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "attempt_number",
        "amount_rial",
        "status",
        "gateway_reference",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("order__order_number", "gateway_reference")
    readonly_fields = tuple(
        field.name
        for field in PaymentAttempt._meta.fields
        if field.name != "gateway_payload"
    )
    exclude = ("gateway_payload",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentEvent)
class PaymentEventAdmin(admin.ModelAdmin):
    list_display = ("event_key", "attempt", "event_type", "created_at")
    readonly_fields = tuple(field.name for field in PaymentEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class PaymentExceptionResolutionForm(forms.Form):
    outcome = forms.ChoiceField(
        choices=[
            ("fulfill", "Authorize fulfillment"),
            ("not_paid", "Confirm no payment"),
            ("refunded", "Confirm external refund"),
        ]
    )
    reason = forms.CharField(max_length=255)
    evidence_reference = forms.CharField(max_length=160)
    refund_reference = forms.CharField(max_length=160, required=False)
    refund_confirmed = forms.BooleanField(
        required=False, label="I confirm the external refund is complete"
    )


@admin.register(PaymentException)
class PaymentExceptionAdmin(admin.ModelAdmin):
    list_display = ("attempt", "kind", "resolved_at", "resolution_link", "created_at")

    def get_urls(self):
        return [
            path(
                "<int:object_id>/resolve/",
                self.admin_site.admin_view(self.resolve_view),
                name="payments_paymentexception_resolve",
            )
        ] + super().get_urls()

    def resolution_link(self, obj):
        if not obj.resolved_at:
            return format_html(
                '<a href="{}">Resolve exception</a>',
                reverse("admin:payments_paymentexception_resolve", args=[obj.pk]),
            )
        return "Resolved"

    resolution_link.short_description = "Manual resolution"

    def resolve_view(self, request, object_id):
        exception = get_object_or_404(
            PaymentException.objects.select_related("attempt__order"), pk=object_id
        )
        if not self.has_change_permission(request, exception):
            return HttpResponseForbidden(
                "You do not have permission to resolve payment exceptions."
            )
        if request.method == "POST":
            form = PaymentExceptionResolutionForm(request.POST)
            if form.is_valid():
                try:
                    resolve_payment_exception(
                        exception_id=exception.pk,
                        actor=request.user,
                        **form.cleaned_data,
                    )
                    self.message_user(
                        request,
                        "Payment exception resolution recorded.",
                        messages.SUCCESS,
                    )
                    return redirect("admin:payments_paymentexception_changelist")
                except (
                    PaymentResolutionError,
                    InvalidPaymentTransition,
                    InvalidOrderTransition,
                    InsufficientStock,
                    ValueError,
                ) as exc:
                    form.add_error(None, str(exc))
        else:
            form = PaymentExceptionResolutionForm()
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "exception": exception,
            "form": form,
            "title": "Payment exception resolution",
        }
        return TemplateResponse(
            request, "admin/payments/paymentexception/resolve.html", context
        )

    readonly_fields = tuple(field.name for field in PaymentException._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    fields = (
        "attempt",
        "kind",
        "description",
        "resolved_at",
        "resolution",
        "resolved_by",
        "created_at",
    )


@admin.register(PaymentAttemptStatusHistory)
class PaymentAttemptStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "attempt",
        "previous_status",
        "new_status",
        "actor",
        "reason",
        "created_at",
    )
    readonly_fields = tuple(
        field.name for field in PaymentAttemptStatusHistory._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
