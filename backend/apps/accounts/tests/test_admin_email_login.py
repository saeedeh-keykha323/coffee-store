import os
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AdminEmailLoginTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="Admin@Coffee.test",
            password="StrongPassword!123",
        )
        self.customer = User.objects.create_user(
            mobile="09123456788",
            password="StrongPassword!123",
            is_phone_verified=True,
            is_active=True,
        )

    def test_superuser_is_created_without_mobile(self):
        self.assertEqual(User.USERNAME_FIELD, "mobile")
        self.assertIsNone(self.admin.mobile)
        self.assertEqual(self.admin.email, "admin@coffee.test")
        self.assertTrue(self.admin.is_staff)
        self.assertTrue(self.admin.is_superuser)

    def test_createsuperuser_command_asks_for_email_not_mobile(self):
        output = StringIO()
        with patch.dict(
            os.environ, {"DJANGO_SUPERUSER_PASSWORD": "CommandPassword!123"}
        ):
            call_command(
                "createsuperuser",
                email="second-admin@coffee.test",
                interactive=False,
                stdout=output,
            )
        created = User.objects.get(email="second-admin@coffee.test")
        self.assertIsNone(created.mobile)
        self.assertTrue(created.is_superuser)
        self.assertIn("Superuser created", output.getvalue())

    def test_staff_can_log_in_to_admin_with_email(self):
        response = self.client.post(
            reverse("admin:login"),
            {
                "username": "admin@coffee.test",
                "password": "StrongPassword!123",
                "next": reverse("admin:index"),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.endswith(reverse("admin:index")))

    def test_admin_login_form_displays_email_not_mobile_or_username(self):
        response = self.client.get(reverse("admin:login"))
        self.assertContains(response, "Email address")
        self.assertNotContains(response, "Mobile")
        self.assertNotContains(response, "Username:")

    def test_staff_email_login_is_case_insensitive(self):
        response = self.client.post(
            reverse("admin:login"),
            {
                "username": "ADMIN@COFFEE.TEST",
                "password": "StrongPassword!123",
                "next": reverse("admin:index"),
            },
        )
        self.assertEqual(response.status_code, 302)

    def test_customer_cannot_log_in_to_admin_with_email(self):
        self.customer.email = "customer@coffee.test"
        self.customer.save(update_fields=["email"])
        response = self.client.post(
            reverse("admin:login"),
            {
                "username": "customer@coffee.test",
                "password": "StrongPassword!123",
                "next": reverse("admin:index"),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_customer_mobile_authentication_still_works(self):
        user = authenticate(mobile="09123456788", password="StrongPassword!123")
        self.assertEqual(user, self.customer)

    def test_superuser_requires_email(self):
        with self.assertRaisesMessage(
            ValueError, "A superuser must have an email address."
        ):
            User.objects.create_superuser(email="", password="StrongPassword!123")

    def test_staff_email_is_unique_case_insensitively(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="ADMIN@COFFEE.TEST",
                password="AnotherStrongPassword!123",
            )
