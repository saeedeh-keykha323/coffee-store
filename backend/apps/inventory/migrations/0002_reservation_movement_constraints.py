from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('inventory', '0001_initial')]
    operations = [
        migrations.AddConstraint(
            model_name='reservation',
            constraint=models.CheckConstraint(
                condition=models.Q(quantity__gte=1, quantity__lte=10),
                name='reservation_quantity_1_10',
            ),
        ),
        migrations.AddConstraint(
            model_name='stockmovement',
            constraint=models.CheckConstraint(
                condition=~models.Q(quantity=0),
                name='stock_movement_nonzero',
            ),
        ),
    ]
