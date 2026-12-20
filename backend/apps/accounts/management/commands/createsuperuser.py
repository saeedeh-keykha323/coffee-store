import getpass
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import DEFAULT_DB_ALIAS


class Command(BaseCommand):
    help = "Create a Django admin superuser using email and password only."

    def add_arguments(self, parser):
        parser.add_argument("--email", dest="email")
        parser.add_argument(
            "--noinput", "--no-input", action="store_false", dest="interactive"
        )
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.set_defaults(interactive=True)

    def handle(self, *args, **options):
        user_model = get_user_model()
        email = (
            (options.get("email") or os.environ.get("DJANGO_SUPERUSER_EMAIL") or "")
            .strip()
            .lower()
        )
        interactive = options["interactive"]

        if not email and interactive:
            email = input("Email address: ").strip().lower()
        if not email:
            raise CommandError("Provide --email or DJANGO_SUPERUSER_EMAIL.")

        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError("Enter a valid email address.") from exc

        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        if interactive:
            password = getpass.getpass("Password: ")
            confirmation = getpass.getpass("Password (again): ")
            if password != confirmation:
                raise CommandError("The two password fields did not match.")
        elif not password:
            raise CommandError("Set DJANGO_SUPERUSER_PASSWORD when using --noinput.")

        candidate = user_model(email=email)
        try:
            validate_password(password, user=candidate)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc

        try:
            user_model.objects.db_manager(options["database"]).create_superuser(
                email=email,
                password=password,
            )
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS(f"Superuser created for {email}."))
