from django.conf import settings
from django.urls import path

from apps.payments.views import PaymentCallbackView, PaymentInitiateView

urlpatterns = [
    path("payments/initiate/", PaymentInitiateView.as_view(), name="payment-initiate"),
    path("payments/callback/", PaymentCallbackView.as_view(), name="payment-callback"),
]

if settings.DEBUG:
    from apps.payments.views import DevelopmentPaymentCompleteView

    urlpatterns.append(
        path(
            "payments/dev-complete/",
            DevelopmentPaymentCompleteView.as_view(),
            name="payment-dev-complete",
        )
    )
