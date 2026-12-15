from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial=True
    dependencies=[('orders','0001_initial')]
    operations=[
        migrations.CreateModel(name='ShippingConfiguration',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('fee_rial',models.PositiveBigIntegerField(default=0)),('is_configured',models.BooleanField(default=False)),('updated_at',models.DateTimeField(auto_now=True))]),
        migrations.CreateModel(name='Shipment',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('carrier_name',models.CharField(blank=True,max_length=100)),('tracking_code',models.CharField(blank=True,max_length=120)),('shipped_at',models.DateTimeField(blank=True,null=True)),('delivered_at',models.DateTimeField(blank=True,null=True)),('notes',models.TextField(blank=True)),('order',models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name='shipment',to='orders.order'))]),
    ]
