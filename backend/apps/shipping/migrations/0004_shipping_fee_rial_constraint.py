from django.db import migrations, models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


def validate_existing_fees(apps, schema_editor):
    Configuration = apps.get_model("shipping", "ShippingConfiguration")
    if any(fee % 10 for fee in Configuration.objects.values_list("fee_rial", flat=True).iterator()):
        raise RuntimeError("Existing shipping fees must be multiples of 10 Rial before migration.")


class Migration(migrations.Migration):
    dependencies = [("shipping", "0003_single_configured_shipping_fee")]
    operations = [
        migrations.RunPython(validate_existing_fees, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="shippingconfiguration",
            constraint=models.CheckConstraint(
                condition=Exact(Mod(F("fee_rial"), Value(10)), Value(0)),
                name="shipping_fee_rial_valid",
            ),
        ),
    ]
