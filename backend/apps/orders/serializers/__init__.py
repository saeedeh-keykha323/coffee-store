from rest_framework import serializers

from apps.orders.models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            "product_name",
            "variant_title",
            "sku",
            "unit_price_rial",
            "quantity",
            "line_total_rial",
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "order_number",
            "status",
            "subtotal_rial",
            "shipping_rial",
            "total_rial",
            "address_snapshot",
            "payment_deadline",
            "created_at",
            "items",
        ]


class CheckoutInputSerializer(serializers.Serializer):
    address_id = serializers.UUIDField()
    cart_fingerprint = serializers.CharField(min_length=64, max_length=64)
    confirm_price_changes = serializers.BooleanField(required=False, default=False)
    confirmed_prices = serializers.DictField(
        child=serializers.IntegerField(min_value=0), required=False, default=dict
    )
