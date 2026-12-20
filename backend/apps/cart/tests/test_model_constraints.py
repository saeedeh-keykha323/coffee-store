from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.models import User
from apps.cart.models import Cart, CartItem
from apps.catalog.models import Category, Product, ProductVariant


class CartPriceSnapshotConstraintTests(TestCase):
    def test_price_snapshot_must_be_multiple_of_ten_rial(self):
        user = User.objects.create_user(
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
        variant = ProductVariant.objects.create(
            product=product, sku="COF-1", title="250g", price_rial=10_000
        )
        cart = Cart.objects.create(user=user)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CartItem.objects.create(
                    cart=cart, variant=variant, quantity=1, price_at_add_rial=10_001
                )
