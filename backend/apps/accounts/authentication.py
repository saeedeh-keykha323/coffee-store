from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class CookieOrHeaderJWTAuthentication(JWTAuthentication):
    # Access tokens are deliberately memory-only and supplied through Authorization.
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not user.is_phone_verified and not user.is_staff:
            raise AuthenticationFailed(
                "Phone verification is required.", code="phone_not_verified"
            )
        return user
