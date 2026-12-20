"""Regression tests for domain-owned URL composition and cart service packaging."""

from importlib import import_module

from django.test import SimpleTestCase
from django.urls import resolve


class DomainURLCompositionTests(SimpleTestCase):
    def test_each_domain_app_exposes_its_own_url_module(self):
        for app in (
            "accounts",
            "catalog",
            "cart",
            "inventory",
            "orders",
            "payments",
            "shipping",
        ):
            with self.subTest(app=app):
                module = import_module(f"apps.{app}.urls")
                self.assertTrue(hasattr(module, "urlpatterns"))

    def test_existing_api_paths_resolve_to_class_based_views(self):
        cases = {
            "/api/v1/auth/register/": "RegisterView",
            "/api/v1/auth/login/": "LoginView",
            "/api/v1/categories/": "CategoryViewSet",
            "/api/v1/products/": "ProductViewSet",
            "/api/v1/cart/": "CartView",
            "/api/v1/checkout/": "CheckoutView",
            "/api/v1/orders/": "MyOrdersView",
            "/api/v1/payments/initiate/": "PaymentInitiateView",
            "/api/v1/store/contact/": "StoreContactView",
        }
        for path, expected_class in cases.items():
            with self.subTest(path=path):
                match = resolve(path)
                view_class = getattr(match.func, "view_class", None) or getattr(
                    match.func, "cls", None
                )
                self.assertIsNotNone(view_class)
                self.assertEqual(view_class.__name__, expected_class)


class CartServicePackageTests(SimpleTestCase):
    def test_cart_business_service_imports_from_package(self):
        module = import_module("apps.cart.services.cart")
        self.assertTrue(callable(module.add_item))
        self.assertTrue(issubclass(module.CartRuleError, Exception))

    def test_legacy_module_package_name_collision_is_absent(self):
        from pathlib import Path

        cart_dir = Path(__file__).resolve().parents[3] / "apps" / "cart"
        self.assertFalse((cart_dir / "services.py").exists())
        self.assertTrue((cart_dir / "services" / "__init__.py").exists())
