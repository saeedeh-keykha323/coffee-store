from django.test import SimpleTestCase, override_settings
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.accounts import views as account_views
from apps.accounts.views import AddressViewSet, MeView
from apps.cart.views import CartView
from apps.catalog import views as catalog_views
from apps.orders import views as order_views
from apps.payments.views import (
    DevelopmentPaymentCompleteView,
    PaymentCallbackView,
    PaymentInitiateView,
)
from apps.shipping.views import StoreContactView
from common.health import HealthView


class PermissionPolicyTests(SimpleTestCase):
    def test_global_default_is_authenticated(self):
        from rest_framework.settings import api_settings

        self.assertEqual(
            list(api_settings.DEFAULT_PERMISSION_CLASSES), [IsAuthenticated]
        )

    def test_public_endpoints_explicitly_opt_out_of_customer_authentication(self):
        public_views = [
            account_views.RegisterView,
            account_views.OTPResendView,
            account_views.LoginView,
            account_views.CSRFTokenView,
            account_views.OTPVerifyView,
            account_views.RefreshView,
            account_views.PasswordRecoveryStartView,
            account_views.PasswordRecoveryVerifyView,
            account_views.PasswordRecoveryCompleteView,
            account_views.LogoutView,
            catalog_views.CategoryViewSet,
            catalog_views.ProductViewSet,
            StoreContactView,
            HealthView,
            PaymentCallbackView,
        ]
        for view in public_views:
            with self.subTest(view=view.__name__):
                self.assertIn(AllowAny, view.permission_classes)
                self.assertEqual(view.authentication_classes, [])

    def test_customer_endpoints_require_authentication(self):
        private_views = [
            CartView,
            order_views.CheckoutView,
            order_views.MyOrdersView,
            order_views.OrderDetailView,
            order_views.CheckoutSummaryView,
            PaymentInitiateView,
            DevelopmentPaymentCompleteView,
            MeView,
            AddressViewSet,
        ]
        for view in private_views:
            with self.subTest(view=view.__name__):
                self.assertIn(IsAuthenticated, view.permission_classes)
