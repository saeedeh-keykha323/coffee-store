from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings

class Migration(migrations.Migration):
    initial=True
    dependencies=[migrations.swappable_dependency(settings.AUTH_USER_MODEL),('catalog','0001_initial')]
    operations=[
        migrations.CreateModel(name='Cart',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('updated_at',models.DateTimeField(auto_now=True)),('user',models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name='cart',to=settings.AUTH_USER_MODEL))]),
        migrations.CreateModel(name='CartItem',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('quantity',models.PositiveSmallIntegerField()),('cart',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name='items',to='cart.cart')),('variant',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='catalog.productvariant'))],options={'constraints':[models.UniqueConstraint(fields=('cart','variant'),name='unique_variant_per_cart'),models.CheckConstraint(condition=models.Q(('quantity__gte',1),('quantity__lte',10)),name='cart_quantity_1_10')]}),
    ]
