from django.core.management.base import BaseCommand

from apps.catalog.models import Category


class Command(BaseCommand):
    help = "Create missing coffee categories without changing existing records."

    def handle(self, *args, **options):
        for slug, name in [
            ("coffee-beans", "دانه قهوه"),
            ("ground-coffee", "قهوه آسیاب‌شده"),
            ("espresso", "ترکیب اسپرسو"),
            ("filter-coffee", "قهوه فیلتری"),
        ]:
            if (
                Category.objects.filter(slug=slug).exists()
                or Category.objects.filter(name=name).exists()
            ):
                continue
            Category.objects.create(slug=slug, name=name, is_active=True)
        self.stdout.write("Category initialization complete.")
