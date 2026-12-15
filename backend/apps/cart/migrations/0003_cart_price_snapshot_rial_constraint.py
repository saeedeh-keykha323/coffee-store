from django.db import migrations, models
from django.db.models import F, Q, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


def validate_existing_prices(apps, schema_editor):
    CartItem = apps.get_model("cart", "CartItem")
    for amount in CartItem.objects.exclude(price_at_add_rial__isnull=True).values_list("price_at_add_rial", flat=True).iterator():
        if amount % 10:
            raise RuntimeError("Existing cart price snapshots must be multiples of 10 Rial before migration.")


class Migration(migrations.Migration):
    dependencies = [("cart", "0002_cartitem_price_at_add"), ("catalog", "0003_variant_price_rial_constraint")]
    operations = [
        migrations.RunPython(validate_existing_prices, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="cartitem",
            constraint=models.CheckConstraint(
                condition=Q(price_at_add_rial__isnull=True) | Exact(Mod(F("price_at_add_rial"), Value(10)), Value(0)),
                name="cart_price_at_add_rial_valid",
            ),
        ),
    ]
