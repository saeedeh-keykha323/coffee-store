from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.catalog.models import Category, Product, ProductVariant


class ProductVariantMoneyConstraintTests(TestCase):
    def test_price_must_be_a_multiple_of_ten_rial_at_database_level(self):
        category = Category.objects.create(name="Coffee", slug="coffee")
        product = Product.objects.create(
            category=category,
            name="Test Coffee",
            slug="test-coffee",
            product_type=Product.ProductType.COFFEE,
            description="Test",
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProductVariant.objects.create(
                    product=product,
                    sku="TEST-001",
                    title="250g",
                    price_rial=10_001,
                )
