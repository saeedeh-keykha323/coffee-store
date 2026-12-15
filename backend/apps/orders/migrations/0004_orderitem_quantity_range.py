from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('orders', '0003_order_integrity_constraints')]
    operations = [
        migrations.AddConstraint(
            model_name='orderitem',
            constraint=models.CheckConstraint(
                condition=models.Q(quantity__gte=1, quantity__lte=10),
                name='order_item_quantity_1_10',
            ),
        ),
    ]
