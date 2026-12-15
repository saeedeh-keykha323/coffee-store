from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('payments', '0003_payment_attempt_status_history')]
    operations = [
        migrations.AddConstraint(
            model_name='paymentattempt',
            constraint=models.UniqueConstraint(
                condition=~models.Q(gateway_reference=''),
                fields=('gateway_reference',),
                name='unique_payment_gateway_reference',
            ),
        ),
    ]
