from django.urls import path

from apps.shipping.views import StoreContactView

urlpatterns = [path("store/contact/", StoreContactView.as_view(), name="store-contact")]
