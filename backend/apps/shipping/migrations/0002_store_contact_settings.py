from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('shipping','0001_initial')]
    operations=[migrations.CreateModel(name='StoreContactSettings',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('phone',models.CharField(blank=True,max_length=32)),('email',models.EmailField(blank=True,max_length=254)),('address',models.TextField(blank=True)),('support_hours',models.CharField(blank=True,max_length=160)),('updated_at',models.DateTimeField(auto_now=True))])]
