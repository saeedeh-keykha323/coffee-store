from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.accounts.views import (
    AccountSummaryView,
    AddressViewSet,
    ChangePasswordView,
    CSRFTokenView,
    LoginView,
    LogoutView,
    MeView,
    OTPResendView,
    OTPVerifyView,
    PasswordRecoveryCompleteView,
    PasswordRecoveryStartView,
    PasswordRecoveryVerifyView,
    RefreshView,
    RegisterView,
    StaffLoginView,
)

router = SimpleRouter()
router.register("addresses", AddressViewSet, basename="address")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/staff-login/", StaffLoginView.as_view(), name="auth-staff-login"),
    path("auth/csrf/", CSRFTokenView.as_view(), name="auth-csrf"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/otp/verify/", OTPVerifyView.as_view(), name="auth-otp-verify"),
    path("auth/otp/resend/", OTPResendView.as_view(), name="auth-otp-resend"),
    path(
        "auth/password-recovery/",
        PasswordRecoveryStartView.as_view(),
        name="password-recovery-start",
    ),
    path(
        "auth/password-recovery/verify/",
        PasswordRecoveryVerifyView.as_view(),
        name="password-recovery-verify",
    ),
    path(
        "auth/password-recovery/complete/",
        PasswordRecoveryCompleteView.as_view(),
        name="password-recovery-complete",
    ),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("account/summary/", AccountSummaryView.as_view()),
    path("account/password/", ChangePasswordView.as_view()),
    path("", include(router.urls)),
]
