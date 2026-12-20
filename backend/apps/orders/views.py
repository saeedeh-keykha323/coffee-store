from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.inventory.services.stock import InsufficientStock
from apps.orders.models import Order
from apps.orders.serializers import CheckoutInputSerializer, OrderSerializer
from apps.orders.services.checkout import (
    CheckoutUnavailable,
    PriceChanged,
    checkout_summary,
    create_order,
)
from common.pagination import StorePagination


class CheckoutSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            return Response(checkout_summary(user=request.user))
        except ValueError:
            return Response(
                {
                    "error": {
                        "code": "shipping_configuration_invalid",
                        "message": "تنظیمات هزینه ارسال معتبر نیست.",
                    }
                },
                status=409,
            )


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        key = request.headers.get("Idempotency-Key") or request.data.get(
            "idempotency_key"
        )
        if not key:
            return Response(
                {
                    "error": {
                        "code": "idempotency_required",
                        "message": "Idempotency-Key required.",
                    }
                },
                status=400,
            )
        serializer = CheckoutInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            address = Address.objects.get(
                public_id=serializer.validated_data["address_id"], user=request.user
            )
        except Address.DoesNotExist:
            return Response(
                {"error": {"code": "address_invalid", "message": "آدرس معتبر نیست."}},
                status=400,
            )
        try:
            order = create_order(
                user=request.user,
                address=address,
                idempotency_key=key,
                cart_fingerprint=serializer.validated_data["cart_fingerprint"],
                confirm_price_changes=serializer.validated_data[
                    "confirm_price_changes"
                ],
                confirmed_prices=serializer.validated_data["confirmed_prices"],
            )
        except PriceChanged as exc:
            return Response(
                {
                    "error": {
                        "code": "price_changed",
                        "message": str(exc),
                        "details": exc.changes,
                    }
                },
                status=409,
            )
        except (CheckoutUnavailable, InsufficientStock, ValueError) as exc:
            return Response(
                {"error": {"code": "checkout_unavailable", "message": str(exc)}},
                status=409,
            )
        return Response(OrderSerializer(order).data, status=201)


class MyOrdersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Order.objects.filter(user=request.user).prefetch_related("items")
        paginator = StorePagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(OrderSerializer(page, many=True).data)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_number):
        try:
            order = Order.objects.prefetch_related(
                "items", "payment_attempts", "shipment"
            ).get(order_number=order_number, user=request.user)
        except Order.DoesNotExist:
            return Response(
                {"error": {"code": "not_found", "message": "سفارش یافت نشد."}},
                status=404,
            )
        data = OrderSerializer(order).data
        data["payments"] = [
            {
                "status": p.status,
                "amount_rial": p.amount_rial,
                "reference": p.gateway_reference,
            }
            for p in order.payment_attempts.all()
        ]
        from apps.shipping.models import Shipment

        try:
            shipment = order.shipment
        except Shipment.DoesNotExist:
            shipment = None
        data["shipment"] = (
            None
            if shipment is None
            else {
                "carrier": shipment.carrier_name,
                "tracking_code": shipment.tracking_code,
                "shipped_at": shipment.shipped_at,
                "delivered_at": shipment.delivered_at,
            }
        )
        return Response(data)
