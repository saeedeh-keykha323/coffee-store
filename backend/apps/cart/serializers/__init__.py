from rest_framework import serializers

from common.domain_rules import validate_quantity


class CartItemInputSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=10)

    def validate_quantity(self, value):
        try:
            return validate_quantity(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc


class CartItemUpdateSerializer(serializers.Serializer):
    item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=10)


class CartItemDeleteSerializer(serializers.Serializer):
    item_id = serializers.IntegerField(min_value=1)
