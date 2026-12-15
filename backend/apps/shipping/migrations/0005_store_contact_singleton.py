from django.db import migrations, models


def consolidate_store_contact_settings(apps, schema_editor):
    Settings = apps.get_model("shipping", "StoreContactSettings")
    alias = schema_editor.connection.alias
    rows = list(Settings.objects.using(alias).order_by("-updated_at", "-pk"))
    if not rows:
        return
    canonical = rows[0]
    for field in ("phone", "email", "address", "support_hours"):
        if not getattr(canonical, field):
            value = next((getattr(row, field) for row in rows[1:] if getattr(row, field)), "")
            if value:
                setattr(canonical, field, value)
    canonical.singleton_key = 1
    canonical.save(using=alias, update_fields=["phone", "email", "address", "support_hours", "singleton_key"])
    Settings.objects.using(alias).exclude(pk=canonical.pk).delete()


class Migration(migrations.Migration):
    dependencies = [("shipping", "0004_shipping_fee_rial_constraint")]
    operations = [
        migrations.AddField(
            model_name="storecontactsettings",
            name="singleton_key",
            field=models.PositiveSmallIntegerField(default=1, editable=False, null=True),
        ),
        migrations.RunPython(consolidate_store_contact_settings, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="storecontactsettings",
            name="singleton_key",
            field=models.PositiveSmallIntegerField(default=1, editable=False, unique=True),
        ),
        migrations.AddConstraint(
            model_name="storecontactsettings",
            constraint=models.CheckConstraint(condition=models.Q(singleton_key=1), name="store_contact_singleton_key_one"),
        ),
    ]
