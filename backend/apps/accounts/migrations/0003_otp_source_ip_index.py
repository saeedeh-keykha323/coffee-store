from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_one_default_address')]
    operations = [
        migrations.AddIndex(
            model_name='otpchallenge',
            index=models.Index(fields=['source_ip', 'created_at'], name='accounts_otp_ip_created_idx'),
        ),
    ]
