from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Category, Product, ProductVariant
from apps.inventory.models import Reservation, Stock, StockMovement
from apps.orders.models import Order


class InventoryDatabaseConstraintTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            mobile="+989121234567", password="SafePassword!123"
        )
        category = Category.objects.create(name="Coffee", slug="coffee")
        product = Product.objects.create(
            category=category,
            name="Coffee",
            slug="coffee",
            product_type="coffee",
            description="Test",
        )
        self.variant = ProductVariant.objects.create(
            product=product, sku="COF-1", title="250g", price_rial=10_000
        )
        self.stock, _ = Stock.objects.update_or_create(
            variant=self.variant,
            defaults={"physical_quantity": 5, "reserved_quantity": 0},
        )
        self.order = Order.objects.create(
            user=self.user,
            subtotal_rial=10_000,
            shipping_rial=0,
            total_rial=10_000,
            address_snapshot={},
            idempotency_key="inventory-test",
            payment_deadline=timezone.now(),
        )

    def test_reserved_stock_cannot_exceed_physical_stock(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Stock.objects.filter(pk=self.stock.pk).update(reserved_quantity=6)

    def test_stock_movement_cannot_be_zero(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StockMovement.objects.create(
                    stock=self.stock,
                    kind=StockMovement.Kind.ADJUSTMENT,
                    quantity=0,
                    reason="invalid",
                )

    def test_reservation_quantity_is_limited_to_ten(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Reservation.objects.create(
                    order=self.order,
                    stock=self.stock,
                    quantity=11,
                    expires_at=timezone.now(),
                )
