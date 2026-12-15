from django.db import migrations, models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


def validate_existing_money(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    OrderItem = apps.get_model("orders", "OrderItem")
    for row in Order.objects.values_list("subtotal_rial", "shipping_rial", "total_rial").iterator():
        if any(value % 10 for value in row):
            raise RuntimeError("Existing order amounts must be multiples of 10 Rial before migration.")
    for row in OrderItem.objects.values_list("unit_price_rial", "line_total_rial").iterator():
        if any(value % 10 for value in row):
            raise RuntimeError("Existing order item amounts must be multiples of 10 Rial before migration.")


class Migration(migrations.Migration):
    dependencies = [("orders", "0005_order_idempotency_fingerprint")]
    operations = [
        migrations.RunPython(validate_existing_money, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="order",
            constraint=models.CheckConstraint(
                condition=Exact(Mod(F("subtotal_rial"), Value(10)), Value(0))
                & Exact(Mod(F("shipping_rial"), Value(10)), Value(0))
                & Exact(Mod(F("total_rial"), Value(10)), Value(0)),
                name="order_amounts_rial_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="orderitem",
            constraint=models.CheckConstraint(
                condition=Exact(Mod(F("unit_price_rial"), Value(10)), Value(0))
                & Exact(Mod(F("line_total_rial"), Value(10)), Value(0)),
                name="order_item_amounts_rial_valid",
            ),
        ),
    ]
