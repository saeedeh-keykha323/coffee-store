from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import Categories, Products, Variants, Images, Stocks, Orders, Customers, Payments, StaffAccounts, SettingsView, Overview
router=SimpleRouter()
for prefix, cls in [('categories',Categories),('products',Products),('variants',Variants),('images',Images),('stock',Stocks),('orders',Orders),('customers',Customers),('payments',Payments),('staff',StaffAccounts)]:
    router.register(prefix,cls,basename='manage-'+prefix)
urlpatterns=[path('overview/',Overview.as_view()),path('settings/',SettingsView.as_view()),path('',include(router.urls))]
