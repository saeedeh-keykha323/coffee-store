from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product, ProductVariant
from apps.inventory.models import Stock


class ManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user(
            "09121234567", "CoffeeExample!123", is_active=True, is_phone_verified=True
        )
        self.admin = User.objects.create_superuser(
            "admin@example.com", "CoffeeExample!123"
        )

    def test_customer_cannot_access_management(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get("/api/v1/manage/overview/").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/v1/manage/categories/",
                {"name": "Coffee", "slug": "coffee"},
                format="json",
            ).status_code,
            403,
        )

    def test_staff_login_and_catalog(self):
        response = self.client.post(
            "/api/v1/auth/staff-login/",
            {"email": "admin@example.com", "password": "CoffeeExample!123"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        self.assertEqual(self.client.get("/api/v1/auth/me/").data["is_staff"], True)
        category = self.client.post(
            "/api/v1/manage/categories/",
            {"name": "Coffee", "slug": "coffee"},
            format="json",
        )
        self.assertEqual(category.status_code, 201)
        product = self.client.post(
            "/api/v1/manage/products/",
            {
                "name": "Beans",
                "slug": "beans",
                "category": category.data["id"],
                "product_type": "coffee",
                "description": "Coffee",
            },
            format="json",
        )
        self.assertEqual(product.status_code, 201)
        variant = self.client.post(
            "/api/v1/manage/variants/",
            {
                "product": product.data["id"],
                "sku": "BEAN-1",
                "title": "250g",
                "price_rial": 100000,
            },
            format="json",
        )
        self.assertEqual(variant.status_code, 201)
        stock_obj = Stock.objects.get(variant_id=variant.data["id"])
        stock = self.client.patch(
            f"/api/v1/manage/stock/{stock_obj.pk}/",
            {"physical_quantity": 5},
            format="json",
        )
        self.assertEqual(stock.status_code, 200)
        self.assertEqual(
            self.client.get("/api/v1/products/?category=coffee").data["count"], 1
        )
        self.assertEqual(
            self.client.get("/api/v1/products/?min_price=200000").data["count"], 0
        )

    def test_staff_management_superuser_only(self):
        staff = User.objects.create_user(
            "09121234568",
            "CoffeeExample!123",
            is_staff=True,
            is_active=True,
            is_phone_verified=True,
        )
        self.client.force_authenticate(staff)
        self.assertEqual(self.client.get("/api/v1/manage/overview/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/manage/staff/").status_code, 403)

    def test_oversized_image_returns_field_error(self):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        category = Category.objects.create(name="Image test", slug="image-test")
        product = Product.objects.create(
            category=category,
            name="Image test",
            slug="image-test",
            product_type="coffee",
            description="Test",
        )
        self.client.force_authenticate(self.admin)
        buffer = BytesIO()
        Image.new("RGB", (1, 1)).save(buffer, format="PNG")
        content = buffer.getvalue() + b"\0" * (5 * 1024 * 1024)
        upload = SimpleUploadedFile("photo.png", content, content_type="image/png")
        response = self.client.post(
            "/api/v1/manage/images/",
            {"product": product.pk, "image": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("image", response.data["error"]["details"])
