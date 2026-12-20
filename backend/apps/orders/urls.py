from django.urls import path

from apps.orders.views import (
    CheckoutSummaryView,
    CheckoutView,
    MyOrdersView,
    OrderDetailView,
)

urlpatterns = [
    path("checkout/summary/", CheckoutSummaryView.as_view(), name="checkout-summary"),
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("orders/", MyOrdersView.as_view(), name="my-orders"),
    path("orders/<str:order_number>/", OrderDetailView.as_view(), name="order-detail"),
]
