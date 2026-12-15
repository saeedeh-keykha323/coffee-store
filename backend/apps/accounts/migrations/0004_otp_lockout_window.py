from datetime import timedelta
from django.db import migrations, models


def backfill_lockout_windows(apps, schema_editor):
    OTPChallenge = apps.get_model('accounts', 'OTPChallenge')
    for challenge in OTPChallenge.objects.filter(attempts__gte=5, consumed_at__isnull=False, locked_until__isnull=True).iterator():
        challenge.locked_until = challenge.consumed_at + timedelta(minutes=15)
        challenge.save(update_fields=['locked_until'])


class Migration(migrations.Migration):
    dependencies = [('accounts', '0003_otp_source_ip_index')]
    operations = [
        migrations.AddField(
            model_name='otpchallenge',
            name='locked_until',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_lockout_windows, migrations.RunPython.noop),
    ]
