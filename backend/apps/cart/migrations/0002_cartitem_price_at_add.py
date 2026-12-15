from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('cart','0001_initial')]
    operations=[migrations.AddField(model_name='cartitem',name='price_at_add_rial',field=models.PositiveBigIntegerField(blank=True,null=True))]
