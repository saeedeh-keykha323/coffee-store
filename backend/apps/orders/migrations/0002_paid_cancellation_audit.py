from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('orders','0001_initial')]
    operations=[
        migrations.AddField(model_name='order',name='cancellation_reason',field=models.CharField(blank=True,max_length=255)),
        migrations.AddField(model_name='order',name='manual_refund_reference',field=models.CharField(blank=True,max_length=160)),
        migrations.AddField(model_name='order',name='manual_refund_confirmed_at',field=models.DateTimeField(blank=True,null=True)),
        migrations.AddField(model_name='order',name='stock_restoration_confirmed_at',field=models.DateTimeField(blank=True,null=True)),
    ]
