from django.db import migrations, models
from django.db.models import Q


def keep_latest_configured(apps, schema_editor):
    Configuration = apps.get_model("shipping", "ShippingConfiguration")
    configured = Configuration.objects.filter(is_configured=True).order_by("-updated_at", "-pk")
    keep_id = configured.values_list("pk", flat=True).first()
    if keep_id is not None:
        configured.exclude(pk=keep_id).update(is_configured=False)


class Migration(migrations.Migration):
    dependencies = [("shipping", "0002_store_contact_settings")]
    operations = [
        migrations.RunPython(keep_latest_configured, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="shippingconfiguration",
            constraint=models.UniqueConstraint(
                fields=("is_configured",),
                condition=Q(is_configured=True),
                name="one_configured_shipping_fee",
            ),
        ),
    ]
