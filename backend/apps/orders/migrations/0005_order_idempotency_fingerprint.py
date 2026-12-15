from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('orders', '0004_orderitem_quantity_range')]
    operations = [
        migrations.AddField(
            model_name='order',
            name='idempotency_fingerprint',
            field=models.CharField(blank=True, default='', max_length=64),
        ),
    ]
