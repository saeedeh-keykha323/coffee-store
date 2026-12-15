from datetime import timedelta
import django.utils.timezone
from django.db import migrations, models
from django.db.models import F


def align_existing_expiries(apps, schema_editor):
    OTPChallenge = apps.get_model('accounts', 'OTPChallenge')
    OTPChallenge.objects.update(expires_at=F('created_at') + timedelta(minutes=2))


class Migration(migrations.Migration):
    dependencies = [('accounts', '0004_otp_lockout_window')]
    operations = [
        migrations.AlterField(
            model_name='otpchallenge',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now, editable=False),
        ),
        migrations.RunPython(align_existing_expiries, migrations.RunPython.noop),
    ]
