from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers

from apps.catalog.models import Category, Product, ProductVariant


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]


class VariantSerializer(serializers.ModelSerializer):
    price_toman = serializers.SerializerMethodField()
    available_quantity = serializers.SerializerMethodField()
    is_purchasable = serializers.SerializerMethodField()

    def get_price_toman(self, obj):
        return obj.price_rial // 10

    def get_available_quantity(self, obj):
        try:
            return obj.stock.available_quantity
        except ObjectDoesNotExist:
            return 0

    def get_is_purchasable(self, obj):
        return obj.is_active and self.get_available_quantity(obj) > 0

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "title",
            "price_rial",
            "price_toman",
            "weight_grams",
            "option_label",
            "is_active",
            "available_quantity",
            "is_purchasable",
        ]


class ProductSerializer(serializers.ModelSerializer):
    variants = VariantSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    images = serializers.SerializerMethodField()

    def get_images(self, obj):
        request = self.context.get("request")
        return [
            {
                "url": request.build_absolute_uri(x.image.url)
                if request
                else x.image.url,
                "alt": x.alt_text,
                "primary": x.is_primary,
            }
            for x in obj.images.all()
        ]

    class Meta:
        model = Product
        fields = "__all__"
