from django.db import migrations, models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


def validate_existing_amounts(apps, schema_editor):
    Attempt = apps.get_model("payments", "PaymentAttempt")
    if any(
        amount % 10
        for amount in Attempt.objects.values_list("amount_rial", flat=True).iterator()
    ):
        raise RuntimeError(
            "Existing payment attempt amounts must be multiples of 10 Rial before migration."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("payments", "0004_unique_gateway_reference"),
        ("orders", "0006_money_rial_constraints"),
    ]

    operations = [
        migrations.RunPython(
            validate_existing_amounts,
            migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name="paymentattempt",
            constraint=models.CheckConstraint(
                condition=Exact(Mod(F("amount_rial"), Value(10)), Value(0)),
                name="payment_amount_rial_valid",
            ),
        ),
    ]