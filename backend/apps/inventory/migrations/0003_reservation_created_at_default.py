from datetime import timedelta
import django.utils.timezone
from django.db import migrations, models


def align_existing_reservation_expiries(apps, schema_editor):
    Reservation = apps.get_model('inventory', 'Reservation')
    from django.db.models import F
    Reservation.objects.update(expires_at=F('created_at') + timedelta(minutes=15))


class Migration(migrations.Migration):
    dependencies = [('inventory', '0002_reservation_movement_constraints')]
    operations = [
        migrations.AlterField(
            model_name='reservation',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now, editable=False),
        ),
        migrations.RunPython(align_existing_reservation_expiries, migrations.RunPython.noop),
    ]
