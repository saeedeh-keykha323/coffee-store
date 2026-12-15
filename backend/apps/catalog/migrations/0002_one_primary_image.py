from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('catalog','0001_initial')]
    operations=[migrations.AddConstraint(model_name='productimage',constraint=models.UniqueConstraint(condition=models.Q(('is_primary',True)),fields=('product',),name='one_primary_image_per_product'))]
