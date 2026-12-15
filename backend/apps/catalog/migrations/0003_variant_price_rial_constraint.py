from django.db import migrations, models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


def validate_existing_prices(apps, schema_editor):
    Variant = apps.get_model("catalog", "ProductVariant")
    for amount in Variant.objects.values_list("price_rial", flat=True).iterator():
        if amount % 10:
            raise RuntimeError("Existing ProductVariant prices must be multiples of 10 Rial before migration.")


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_one_primary_image")]
    operations = [
        migrations.RunPython(validate_existing_prices, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="productvariant",
            constraint=models.CheckConstraint(
                condition=models.Q(price_rial__gte=0) & Exact(Mod(F("price_rial"), Value(10)), Value(0)),
                name="variant_price_rial_valid",
            ),
        ),
    ]
