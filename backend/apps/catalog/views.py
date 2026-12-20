from django.db.models import Exists, Min, OuterRef, Q
from rest_framework import filters, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny

from apps.catalog.models import Category, Product, ProductVariant
from apps.catalog.serializers import CategorySerializer, ProductSerializer
from common.money import validate_rial_amount


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = []
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = []
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description", "origin", "tasting_notes"]
    ordering_fields = ["name", "created_at", "min_price_rial"]
    ordering = "-created_at"

    def get_queryset(self):
        queryset = (
            Product.objects.filter(is_active=True, category__is_active=True)
            .select_related("category")
            .prefetch_related("variants__stock", "images")
        )
        queryset = queryset.annotate(
            min_price_rial=Min(
                "variants__price_rial", filter=Q(variants__is_active=True)
            )
        )
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)
        if self.request.query_params.get("featured") == "true":
            queryset = queryset.filter(is_featured=True)

        for field in ("origin", "roast_level", "processing_method"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        minimum = self.request.query_params.get("min_price")
        maximum = self.request.query_params.get("max_price")
        try:
            minimum_value = validate_rial_amount(int(minimum)) if minimum else None
            maximum_value = validate_rial_amount(int(maximum)) if maximum else None
        except (ValueError, TypeError):
            raise ValidationError({"price": "حد قیمت باید مبلغ معتبر ریالی باشد."})
        if (
            minimum_value is not None
            and maximum_value is not None
            and minimum_value > maximum_value
        ):
            raise ValidationError(
                {"price": "حداقل قیمت نمی‌تواند از حداکثر قیمت بیشتر باشد."}
            )
        if minimum_value is not None or maximum_value is not None:
            matching_variants = ProductVariant.objects.filter(
                product_id=OuterRef("pk"), is_active=True
            )
            if minimum_value is not None:
                matching_variants = matching_variants.filter(
                    price_rial__gte=minimum_value
                )
            if maximum_value is not None:
                matching_variants = matching_variants.filter(
                    price_rial__lte=maximum_value
                )
            queryset = queryset.annotate(
                has_price_match=Exists(matching_variants)
            ).filter(has_price_match=True)
        return queryset
