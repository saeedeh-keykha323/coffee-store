from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.models import Cart, CartItem
from apps.cart.serializers import (
    CartItemDeleteSerializer,
    CartItemInputSerializer,
    CartItemUpdateSerializer,
)
from apps.cart.services import CartRuleError, add_item
from apps.catalog.models import ProductVariant
from apps.inventory.models import Stock


class CartView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        items = cart.items.select_related("variant", "variant__product").all()
        rows = []
        subtotal = 0
        for item in items:
            line = item.variant.price_rial * item.quantity
            subtotal += line
            rows.append(
                {
                    "id": item.pk,
                    "variant_id": item.variant_id,
                    "product": item.variant.product.name,
                    "variant": item.variant.title,
                    "sku": item.variant.sku,
                    "quantity": item.quantity,
                    "price_at_add_rial": item.price_at_add_rial,
                    "unit_price_rial": item.variant.price_rial,
                    "price_changed": item.price_at_add_rial is not None
                    and item.price_at_add_rial != item.variant.price_rial,
                    "line_total_rial": line,
                }
            )
        return Response(
            {"items": rows, "subtotal_rial": subtotal, "subtotal_toman": subtotal // 10}
        )

    def post(self, request):
        serializer = CartItemInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            variant = ProductVariant.objects.select_related("product").get(
                pk=serializer.validated_data["variant_id"], is_active=True
            )
            item = add_item(
                request.user, variant, serializer.validated_data["quantity"]
            )
        except (
            ProductVariant.DoesNotExist,
            ValueError,
            TypeError,
            CartRuleError,
        ) as exc:
            return Response(
                {"error": {"code": "cart_rule", "message": str(exc)}}, status=400
            )
        return Response({"id": item.pk, "quantity": item.quantity}, status=201)

    @transaction.atomic
    def patch(self, request):
        serializer = CartItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = Cart.objects.filter(user=request.user).first()
        if not cart:
            return Response(
                {"error": {"code": "not_found", "message": "آیتم یافت نشد."}},
                status=404,
            )
        Cart.objects.select_for_update().get(pk=cart.pk)
        try:
            item = (
                CartItem.objects.select_for_update()
                .select_related("variant")
                .get(pk=serializer.validated_data["item_id"], cart__user=request.user)
            )
        except CartItem.DoesNotExist:
            return Response(
                {"error": {"code": "not_found", "message": "آیتم یافت نشد."}},
                status=404,
            )
        if not item.variant.is_active or not item.variant.product.is_active:
            return Response(
                {
                    "error": {
                        "code": "unavailable",
                        "message": "این محصول یا گونه دیگر قابل خرید نیست.",
                    }
                },
                status=400,
            )
        quantity = serializer.validated_data["quantity"]
        stock = Stock.objects.select_for_update().filter(variant=item.variant).first()
        if not stock or quantity > stock.available_quantity:
            return Response(
                {"error": {"code": "stock", "message": "موجودی کافی نیست."}}, status=400
            )
        item.quantity = quantity
        item.save(update_fields=["quantity"])
        return self.get(request)

    @transaction.atomic
    def delete(self, request):
        serializer = CartItemDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = Cart.objects.filter(user=request.user).first()
        if not cart:
            return Response(
                {"error": {"code": "not_found", "message": "آیتم یافت نشد."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        Cart.objects.select_for_update().get(pk=cart.pk)
        item = (
            CartItem.objects.select_for_update()
            .filter(
                pk=serializer.validated_data["item_id"],
                cart__user=request.user,
            )
            .first()
        )
        if item is None:
            # Same response for nonexistent and another user's item.
            return Response(
                {"error": {"code": "not_found", "message": "آیتم یافت نشد."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        item.delete()
        return self.get(request)
