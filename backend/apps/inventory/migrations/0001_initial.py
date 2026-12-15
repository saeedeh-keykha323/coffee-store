from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial=True
    dependencies=[migrations.swappable_dependency(settings.AUTH_USER_MODEL),('catalog','0001_initial'),('orders','0001_initial')]
    operations=[
        migrations.CreateModel(name='Stock',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('physical_quantity',models.PositiveIntegerField(default=0)),('reserved_quantity',models.PositiveIntegerField(default=0)),('updated_at',models.DateTimeField(auto_now=True)),('variant',models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name='stock',to='catalog.productvariant'))],options={'constraints':[models.CheckConstraint(condition=models.Q(('reserved_quantity__lte',models.F('physical_quantity'))),name='stock_reserved_lte_physical')]}),
        migrations.CreateModel(name='StockMovement',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('kind',models.CharField(choices=[('adjustment','Adjustment'),('reserved','Reserved'),('released','Released'),('sold','Sold'),('restored','Restored')],max_length=16)),('quantity',models.IntegerField()),('reason',models.CharField(max_length=255)),('created_at',models.DateTimeField(auto_now_add=True)),('actor',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),('stock',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='movements',to='inventory.stock'))]),
        migrations.CreateModel(name='Reservation',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('quantity',models.PositiveIntegerField()),('expires_at',models.DateTimeField()),('state',models.CharField(choices=[('active','Active'),('committed','Committed'),('released','Released'),('reconciliation','Reconciliation')],default='active',max_length=20)),('created_at',models.DateTimeField(auto_now_add=True)),('order',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='reservations',to='orders.order')),('stock',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='inventory.stock'))]),
    ]
