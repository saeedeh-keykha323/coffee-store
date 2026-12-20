from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.orders.models import Order, OrderItem


class OrderMoneyConstraintTests(TestCase):
    def test_order_amounts_must_be_multiples_of_ten_rial(self):
        user = User.objects.create_user(
            mobile="+989121234567", password="SafePassword!123"
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Order.objects.create(
                    user=user,
                    subtotal_rial=10_001,
                    shipping_rial=0,
                    total_rial=10_001,
                    address_snapshot={},
                    idempotency_key="invalid-money",
                    payment_deadline=timezone.now(),
                )

    def test_order_item_amounts_must_be_multiples_of_ten_rial(self):
        user = User.objects.create_user(
            mobile="+989121234567", password="SafePassword!123"
        )
        order = Order.objects.create(
            user=user,
            subtotal_rial=10_000,
            shipping_rial=0,
            total_rial=10_000,
            address_snapshot={},
            idempotency_key="valid-order",
            payment_deadline=timezone.now(),
        )
        from apps.catalog.models import Category, Product, ProductVariant

        category = Category.objects.create(name="Coffee", slug="coffee")
        product = Product.objects.create(
            category=category,
            name="Coffee",
            slug="coffee",
            product_type="coffee",
            description="Test",
        )
        variant = ProductVariant.objects.create(
            product=product, sku="COF-1", title="250g", price_rial=10_000
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                OrderItem.objects.create(
                    order=order,
                    variant=variant,
                    product_name="Coffee",
                    variant_title="250g",
                    sku="COF-1",
                    unit_price_rial=10_001,
                    quantity=1,
                    line_total_rial=10_001,
                )
