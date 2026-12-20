from django import forms
from django.contrib import admin, messages
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from apps.inventory.services.stock import InsufficientStock
from apps.orders.models import Order, OrderItem, OrderStatusHistory
from apps.orders.services.lifecycle import (
    InvalidOrderTransition,
    cancel_paid_order,
    cancel_unpaid_order,
    transition_order,
)


class TransitionForm(forms.Form):
    status = forms.ChoiceField(choices=Order.Status.choices)
    reason = forms.CharField(max_length=255)


class PaidCancellationForm(forms.Form):
    reason = forms.CharField(max_length=255)
    refund_reference = forms.CharField(max_length=160)
    refund_confirmed = forms.BooleanField(
        required=True, label="I confirm the external refund has been completed"
    )
    stock_restorable = forms.BooleanField(
        required=False, label="Goods are physically eligible for resale; restore stock"
    )


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in OrderItem._meta.fields)

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "user",
        "status",
        "total_rial",
        "payment_deadline",
        "manual_cancellation_link",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("order_number", "user__mobile")
    readonly_fields = tuple(field.name for field in Order._meta.fields)
    inlines = (OrderItemInline,)
    actions = ("mark_shipped", "mark_delivered", "cancel_unpaid")

    def get_urls(self):
        return [
            path(
                "<int:object_id>/manual-paid-cancellation/",
                self.admin_site.admin_view(self.manual_paid_cancellation),
                name="orders_order_manual_cancel",
            )
        ] + super().get_urls()

    def manual_cancellation_link(self, obj):
        if obj.status == Order.Status.PROCESSING:
            return format_html(
                '<a href="{}">Manual cancellation</a>',
                reverse("admin:orders_order_manual_cancel", args=[obj.pk]),
            )
        return "—"

    manual_cancellation_link.short_description = "Paid-order review"

    def manual_paid_cancellation(self, request, object_id):
        order = get_object_or_404(Order.objects.select_related("user"), pk=object_id)
        if not self.has_change_permission(request, order):
            return HttpResponseForbidden("You do not have permission to cancel orders.")
        if request.method == "POST":
            form = PaidCancellationForm(request.POST)
            if form.is_valid():
                try:
                    cancel_paid_order(
                        order=order,
                        reason=form.cleaned_data["reason"],
                        refund_reference=form.cleaned_data["refund_reference"],
                        refund_confirmed=form.cleaned_data["refund_confirmed"],
                        stock_restorable=form.cleaned_data["stock_restorable"],
                        actor=request.user,
                    )
                    self.message_user(
                        request,
                        "Paid order cancellation recorded with manual refund evidence.",
                        messages.SUCCESS,
                    )
                    return redirect("admin:orders_order_changelist")
                except (InvalidOrderTransition, InsufficientStock) as exc:
                    form.add_error(None, str(exc))
        else:
            form = PaidCancellationForm()
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "order": order,
            "form": form,
            "title": "Manual paid-order cancellation",
        }
        return TemplateResponse(
            request, "admin/orders/order/manual_cancel.html", context
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Cancel selected unpaid orders")
    def cancel_unpaid(self, request, queryset):
        for order in queryset:
            if order.status != Order.Status.PENDING:
                self.message_user(
                    request,
                    f"{order.order_number}: only pending orders can be cancelled here.",
                    messages.ERROR,
                )
                continue
            try:
                cancel_unpaid_order(
                    order=order,
                    reason="Administrator cancelled unpaid order after confirming no unresolved payment.",
                    actor=request.user,
                )
            except (InvalidOrderTransition, InsufficientStock) as exc:
                self.message_user(
                    request, f"{order.order_number}: {exc}", messages.ERROR
                )

    @admin.action(description="Mark selected orders as shipped")
    def mark_shipped(self, request, queryset):
        for order in queryset:
            try:
                transition_order(
                    order=order,
                    new_status=Order.Status.SHIPPED,
                    reason="Administrator marked shipment as shipped.",
                    actor=request.user,
                )
            except (InvalidOrderTransition, InsufficientStock) as exc:
                self.message_user(
                    request, f"{order.order_number}: {exc}", messages.ERROR
                )

    @admin.action(description="Mark selected orders as delivered")
    def mark_delivered(self, request, queryset):
        for order in queryset:
            try:
                transition_order(
                    order=order,
                    new_status=Order.Status.DELIVERED,
                    reason="Administrator confirmed delivery.",
                    actor=request.user,
                )
            except (InvalidOrderTransition, InsufficientStock) as exc:
                self.message_user(
                    request, f"{order.order_number}: {exc}", messages.ERROR
                )


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "previous_status",
        "new_status",
        "actor",
        "reason",
        "created_at",
    )
    readonly_fields = tuple(field.name for field in OrderStatusHistory._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
