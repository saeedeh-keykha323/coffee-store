from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from rest_framework import filters, serializers, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.catalog.models import Category, Product, ProductImage, ProductVariant
from apps.inventory.models import Stock, StockMovement
from apps.orders.models import Order
from apps.orders.serializers import OrderSerializer
from apps.orders.services.lifecycle import InvalidOrderTransition, transition_order
from apps.payments.models import PaymentAttempt
from apps.shipping.models import Shipment, ShippingConfiguration, StoreContactSettings
from apps.shipping.services.configuration import set_shipping_fee
from common.domain_rules import is_order_transition_allowed
from common.money import validate_rial_amount

User = get_user_model()


class Staff(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.is_staff
        )


class SuperStaff(Staff):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.is_superuser


class CategoryData(serializers.ModelSerializer):
    product_count = serializers.IntegerField(source="products.count", read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "is_active", "product_count"]


class ProductData(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = "__all__"
        read_only_fields = ["created_at"]


class VariantData(serializers.ModelSerializer):
    def validate_price_rial(self, value):
        try:
            return validate_rial_amount(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    class Meta:
        model = ProductVariant
        fields = "__all__"


class ImageData(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = "__all__"

    def validate(self, attrs):
        product = attrs.get("product", getattr(self.instance, "product", None))
        primary = attrs.get("is_primary", getattr(self.instance, "is_primary", False))
        if (
            primary
            and product
            and ProductImage.objects.filter(product=product, is_primary=True)
            .exclude(pk=getattr(self.instance, "pk", None))
            .exists()
        ):
            raise serializers.ValidationError("ابتدا تصویر اصلی قبلی را تغییر دهید.")
        return attrs


class StaffView(viewsets.GenericViewSet):
    permission_classes = [Staff]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    ordering_fields = "__all__"
    parser_classes = [JSONParser, MultiPartParser, FormParser]


from rest_framework.mixins import (
    CreateModelMixin,
    ListModelMixin,
    RetrieveModelMixin,
    UpdateModelMixin,
)


class Editable(
    ListModelMixin, RetrieveModelMixin, CreateModelMixin, UpdateModelMixin, StaffView
):
    pass


from django.db import IntegrityError
from django.db.models.deletion import ProtectedError, RestrictedError


class SafeDelete:
    def destroy(self, request, *args, **kwargs):
        # Preserve protected sales and inventory history.
        try:
            with transaction.atomic():
                obj = self.get_object()
                obj = type(obj).objects.select_for_update().get(pk=obj.pk)
                if isinstance(obj, ProductVariant):
                    stock = (
                        Stock.objects.select_for_update().filter(variant=obj).first()
                    )
                    if stock and (stock.physical_quantity or stock.reserved_quantity):
                        return Response(
                            {
                                "error": {
                                    "code": "stock_remaining",
                                    "message": "ابتدا موجودی فیزیکی و رزروشده را بررسی کنید.",
                                }
                            },
                            status=400,
                        )
                    if stock:
                        stock.delete()
                obj.delete()
        except (ProtectedError, RestrictedError, IntegrityError):
            return Response(
                {
                    "error": {
                        "code": "protected",
                        "message": "این مورد سابقه یا وابستگی دارد و حذف دائمی ممکن نیست. می‌توانید آن را غیرفعال کنید.",
                    }
                },
                status=409,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class Categories(SafeDelete, Editable):
    queryset = Category.objects.all().order_by("name")
    serializer_class = CategoryData
    search_fields = ["name", "slug"]


class Products(SafeDelete, Editable):
    queryset = Product.objects.all().order_by("-created_at")
    serializer_class = ProductData
    search_fields = ["name", "slug", "origin"]

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.query_params.get("category")
        return qs.filter(category_id=category) if category else qs


class Variants(SafeDelete, Editable):
    queryset = ProductVariant.objects.all().order_by("pk")
    serializer_class = VariantData
    search_fields = ["sku", "title", "product__name"]

    def get_queryset(self):
        qs = super().get_queryset()
        product = self.request.query_params.get("product")
        return qs.filter(product_id=product) if product else qs


from rest_framework.mixins import DestroyModelMixin


class Images(DestroyModelMixin, Editable):
    queryset = ProductImage.objects.all().order_by("sort_order", "pk")
    serializer_class = ImageData

    def get_queryset(self):
        qs = super().get_queryset()
        product = self.request.query_params.get("product")
        return qs.filter(product_id=product) if product else qs


class StockData(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    title = serializers.CharField(source="variant.title", read_only=True)
    product_name = serializers.CharField(source="variant.product.name", read_only=True)
    available = serializers.IntegerField(source="available_quantity", read_only=True)

    class Meta:
        model = Stock
        fields = [
            "id",
            "variant",
            "sku",
            "title",
            "product_name",
            "physical_quantity",
            "reserved_quantity",
            "available",
        ]
        read_only_fields = ["reserved_quantity"]

    def validate(self, attrs):
        if (
            self.instance
            and "variant" in attrs
            and attrs["variant"] != self.instance.variant
        ):
            raise serializers.ValidationError("تغییر تنوع موجودی مجاز نیست.")
        return attrs


class Stocks(Editable):
    queryset = Stock.objects.select_related("variant__product").order_by("pk")
    serializer_class = StockData
    search_fields = ["variant__sku", "variant__product__name"]

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            if Stock.objects.filter(variant=s.validated_data["variant"]).exists():
                raise serializers.ValidationError("موجودی این تنوع قبلاً ایجاد شده است.")
            obj = s.save()
            if obj.physical_quantity:
                StockMovement.objects.create(
                    stock=obj,
                    kind="adjustment",
                    quantity=obj.physical_quantity,
                    reason="Initial stock",
                    actor=request.user,
                )
        return Response(self.get_serializer(obj).data, status=201)

    def update(self, request, *args, **kwargs):
        with transaction.atomic():
            obj = Stock.objects.select_for_update().get(pk=self.get_object().pk)
            s = self.get_serializer(
                obj, data=request.data, partial=kwargs.get("partial", False)
            )
            s.is_valid(raise_exception=True)
            quantity = s.validated_data.get("physical_quantity", obj.physical_quantity)
            if quantity < obj.reserved_quantity:
                raise serializers.ValidationError("موجودی کمتر از مقدار رزروشده است.")
            delta = quantity - obj.physical_quantity
            s.save()
            if delta:
                StockMovement.objects.create(
                    stock=obj,
                    kind="adjustment",
                    quantity=delta,
                    reason="Management adjustment",
                    actor=request.user,
                )
        return Response(s.data)


class Orders(ListModelMixin, RetrieveModelMixin, StaffView):
    queryset = (
        Order.objects.select_related("user")
        .prefetch_related("items", "payment_attempts")
        .order_by("-created_at")
    )
    serializer_class = OrderSerializer
    lookup_field = "order_number"
    search_fields = [
        "order_number",
        "user__mobile",
        "user__first_name",
        "user__last_name",
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        value = self.request.query_params.get("status")
        return qs.filter(status=value) if value else qs

    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        data = dict(self.get_serializer(obj).data)
        data["customer"] = {"name": obj.user.get_full_name(), "mobile": obj.user.mobile}
        data["payments"] = list(
            obj.payment_attempts.values("status", "amount_rial", "gateway_reference")
        )
        return Response(data)

    from rest_framework.decorators import action

    @action(detail=True, methods=["post"])
    def transition(self, request, order_number=None):
        obj = self.get_object()
        target = request.data.get("status")
        reason = request.data.get("reason", "")
        if not isinstance(reason, str) or not isinstance(target, str):
            raise serializers.ValidationError("وضعیت و دلیل الزامی است.")
        try:
            if target == "cancelled":
                from apps.orders.services.lifecycle import cancel_unpaid_order

                obj = cancel_unpaid_order(order=obj, reason=reason, actor=request.user)
            elif target in ("shipped", "delivered"):
                with transaction.atomic():
                    if target == "shipped":
                        carrier = request.data.get("carrier", "")
                        tracking = request.data.get("tracking", "")
                        if (
                            not isinstance(carrier, str)
                            or not isinstance(tracking, str)
                            or not carrier.strip()
                            or not tracking.strip()
                            or len(carrier) > 100
                            or len(tracking) > 120
                        ):
                            raise serializers.ValidationError(
                                "شرکت حمل و کد رهگیری معتبر لازم است."
                            )
                        Shipment.objects.update_or_create(
                            order=obj,
                            defaults={
                                "carrier_name": carrier,
                                "tracking_code": tracking,
                            },
                        )
                    obj = transition_order(
                        order=obj, new_status=target, reason=reason, actor=request.user
                    )
            else:
                raise serializers.ValidationError("تغییر وضعیت مجاز نیست.")
        except (InvalidOrderTransition, ValueError) as exc:
            raise serializers.ValidationError(str(exc))
        return Response(self.get_serializer(obj).data)


class CustomerData(serializers.ModelSerializer):
    order_count = serializers.IntegerField(source="orders.count", read_only=True)

    class Meta:
        model = User
        fields = [
            "public_id",
            "first_name",
            "last_name",
            "mobile",
            "email",
            "is_active",
            "is_phone_verified",
            "date_joined",
            "order_count",
        ]
        read_only_fields = fields


class Customers(ListModelMixin, RetrieveModelMixin, StaffView):
    queryset = User.objects.filter(is_staff=False).order_by("-date_joined")
    serializer_class = CustomerData
    lookup_field = "public_id"
    search_fields = ["mobile", "first_name", "last_name", "email"]
    from rest_framework.decorators import action

    @action(detail=True, methods=["get"])
    def orders(self, request, public_id=None):
        qs = self.get_object().orders.all()
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(OrderSerializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, public_id=None):
        obj = self.get_object()
        value = request.data.get("is_active")
        if not isinstance(value, bool):
            raise serializers.ValidationError("وضعیت معتبر نیست.")
        obj.is_active = value
        obj.save(update_fields=["is_active"])
        return Response(self.get_serializer(obj).data)


class Payments(ListModelMixin, RetrieveModelMixin, StaffView):
    queryset = PaymentAttempt.objects.select_related("order").order_by("-created_at")
    search_fields = ["order__order_number", "gateway_reference"]

    class serializer_class(serializers.ModelSerializer):
        order_number = serializers.CharField(
            source="order.order_number", read_only=True
        )
        exception = serializers.SerializerMethodField()

        def get_exception(self, obj):
            from apps.payments.models import PaymentException

            try:
                return {
                    "kind": obj.operational_exception.kind,
                    "description": obj.operational_exception.description,
                    "resolved_at": obj.operational_exception.resolved_at,
                }
            except PaymentException.DoesNotExist:
                return None

        class Meta:
            model = PaymentAttempt
            fields = [
                "id",
                "order_number",
                "attempt_number",
                "amount_rial",
                "status",
                "gateway_reference",
                "verified_at",
                "reconciliation_started_at",
                "next_reconciliation_at",
                "reconciliation_checks",
                "created_at",
                "exception",
            ]


class SettingsView(APIView):
    permission_classes = [Staff]

    def get(self, request):
        contact = StoreContactSettings.objects.first()
        fee = ShippingConfiguration.objects.filter(is_configured=True).first()
        return Response(
            {
                "contact": {
                    k: getattr(contact, k, "")
                    for k in ["phone", "email", "address", "support_hours"]
                },
                "fee_rial": fee.fee_rial if fee else None,
            }
        )

    @transaction.atomic
    def patch(self, request):
        class Contact(serializers.ModelSerializer):
            class Meta:
                model = StoreContactSettings
                fields = ["phone", "email", "address", "support_hours"]

        if "contact" in request.data:
            obj, _ = StoreContactSettings.objects.get_or_create(singleton_key=1)
            s = Contact(obj, data=request.data["contact"], partial=True)
            s.is_valid(raise_exception=True)
            s.save()
        if "fee_rial" in request.data:
            value = request.data["fee_rial"]
            try:
                set_shipping_fee(fee_rial=value)
            except (ValueError, TypeError):
                raise serializers.ValidationError("هزینه ارسال معتبر نیست.")
        return self.get(request)


class Overview(APIView):
    permission_classes = [Staff]

    def get(self, request):
        from datetime import timedelta

        from django.utils import timezone

        paid = Order.objects.filter(payment_attempts__status="succeeded").distinct()
        # Sum orders once even if multiple attempts exist.
        from django.db.models import Subquery

        paid = Order.objects.filter(pk__in=Subquery(paid.values("pk")))
        start = timezone.localdate() - timedelta(days=6)
        daily = []
        for i in range(7):
            day = start + timedelta(days=i)
            daily.append(
                {
                    "date": day.isoformat(),
                    "sales_rial": paid.filter(created_at__date=day).aggregate(
                        v=Sum("total_rial")
                    )["v"]
                    or 0,
                }
            )
        return Response(
            {
                "sales_rial": paid.aggregate(v=Sum("total_rial"))["v"] or 0,
                "orders": Order.objects.count(),
                "customers": User.objects.filter(is_staff=False).count(),
                "products": Product.objects.count(),
                "low_stock": list(
                    Stock.objects.filter(physical_quantity__lte=5).values(
                        "variant__sku", "physical_quantity", "reserved_quantity"
                    )[:20]
                ),
                "recent_orders": list(
                    Order.objects.values(
                        "order_number", "status", "total_rial", "created_at"
                    )[:10]
                ),
                "statuses": list(
                    Order.objects.values("status").annotate(count=Count("id"))
                ),
                "daily": daily,
                "attention": PaymentAttempt.objects.filter(
                    status="reconciliation_required"
                ).count(),
            }
        )


class StaffData(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "public_id",
            "email",
            "first_name",
            "last_name",
            "is_active",
            "is_superuser",
            "password",
        ]
        read_only_fields = ["public_id", "is_superuser"]
        extra_kwargs = {"password": {"write_only": True, "required": False}}

    def create(self, validated_data):
        from django.contrib.auth.password_validation import validate_password

        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "رمز عبور الزامی است."})
        email = validated_data.get("email", "").strip().lower()
        if (
            not email
            or User.objects.filter(email__iexact=email, is_staff=True).exists()
        ):
            raise serializers.ValidationError({"email": "ایمیل معتبر و یکتا لازم است."})
        obj = User(
            email=email,
            is_staff=True,
            is_phone_verified=True,
            **{k: v for k, v in validated_data.items() if k != "email"},
        )
        from django.core.exceptions import ValidationError as DjangoError

        try:
            validate_password(password, obj)
        except DjangoError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        obj.set_password(password)
        obj.save()
        return obj

    def update(self, instance, validated_data):
        if instance.is_superuser:
            raise serializers.ValidationError("ویرایش مدیر کل از این بخش مجاز نیست.")
        if "password" in validated_data:
            raise serializers.ValidationError("تغییر رمز از پنل فنی انجام شود.")
        if (
            "email" in validated_data
            and User.objects.filter(
                email__iexact=validated_data["email"], is_staff=True
            )
            .exclude(pk=instance.pk)
            .exists()
        ):
            raise serializers.ValidationError("ایمیل تکراری است.")
        return super().update(instance, validated_data)


class StaffAccounts(Editable):
    permission_classes = [SuperStaff]
    queryset = User.objects.filter(is_staff=True).order_by("pk")
    serializer_class = StaffData
    lookup_field = "public_id"
    search_fields = ["email", "first_name", "last_name"]
