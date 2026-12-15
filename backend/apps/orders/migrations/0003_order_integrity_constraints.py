from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('orders','0002_paid_cancellation_audit')]
    operations=[
        migrations.AddConstraint(model_name='order',constraint=models.CheckConstraint(condition=models.Q(('total_rial',models.F('subtotal_rial')+models.F('shipping_rial'))),name='order_total_matches_parts')) ,
        migrations.AddConstraint(model_name='orderitem',constraint=models.CheckConstraint(condition=models.Q(('line_total_rial',models.F('unit_price_rial')*models.F('quantity'))),name='order_item_total_matches')),
    ]
