from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .validators import normalize_iranian_mobile


class StoreAuthenticationBackend(ModelBackend):
    """Authenticate staff by email and customers by mobile number."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if password is None:
            return None

        user_model = get_user_model()
        email = kwargs.get("email")
        mobile = kwargs.get("mobile")

        if email is not None:
            user = user_model._default_manager.filter(
                email__iexact=email.strip(),
                is_staff=True,
            ).first()
        elif mobile is not None:
            try:
                normalized_mobile = normalize_iranian_mobile(mobile)
            except ValueError:
                user_model().set_password(password)
                return None

            user = user_model._default_manager.filter(mobile=normalized_mobile).first()
        elif username is not None:
            # Django's admin AuthenticationForm submits the USERNAME_FIELD
            # under the conventional "username" form key. Its visible label
            # is changed to Email address by AdminEmailAuthenticationForm.
            user = user_model._default_manager.filter(
                email__iexact=username.strip(),
                is_staff=True,
            ).first()
        else:
            return None

        if user is None:
            # Match ModelBackend's timing mitigation for unknown accounts.
            user_model().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
