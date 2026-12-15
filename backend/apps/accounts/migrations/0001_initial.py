import uuid
from django.conf import settings
from django.db import migrations, models
import django.contrib.auth.models
import django.utils.timezone
from apps.accounts.models import UserManager

class Migration(migrations.Migration):
    initial = True
    dependencies = [('auth', '0012_alter_user_first_name_max_length')]
    operations = [
        migrations.CreateModel(name='User', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('password', models.CharField(max_length=128, verbose_name='password')),
            ('last_login', models.DateTimeField(blank=True, null=True, verbose_name='last login')),
            ('is_superuser', models.BooleanField(default=False, help_text='Designates that this user has all permissions without explicitly assigning them.', verbose_name='superuser status')),
            ('public_id', models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True)),
            ('mobile', models.CharField(max_length=16, unique=True)),
            ('email', models.EmailField(blank=True, max_length=254)),
            ('first_name', models.CharField(blank=True, max_length=150, verbose_name='first name')),
            ('last_name', models.CharField(blank=True, max_length=150, verbose_name='last name')),
            ('is_phone_verified', models.BooleanField(default=False)),
            ('is_staff', models.BooleanField(default=False, help_text='Designates whether the user can log into this admin site.', verbose_name='staff status')),
            ('is_active', models.BooleanField(default=True, help_text='Designates whether this user should be treated as active.', verbose_name='active')),
            ('date_joined', models.DateTimeField(default=django.utils.timezone.now, verbose_name='date joined')),
            ('groups', models.ManyToManyField(blank=True, help_text='The groups this user belongs to.', related_name='user_set', related_query_name='user', to='auth.group', verbose_name='groups')),
            ('user_permissions', models.ManyToManyField(blank=True, help_text='Specific permissions for this user.', related_name='user_set', related_query_name='user', to='auth.permission', verbose_name='user permissions')),
        ], options={'verbose_name': 'user', 'verbose_name_plural': 'users', 'abstract': False}, managers=[('objects', UserManager())]),
        migrations.CreateModel(name='Address', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('public_id', models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True)),
            ('recipient_name', models.CharField(max_length=160)), ('recipient_mobile', models.CharField(max_length=16)),
            ('province', models.CharField(max_length=80)), ('city', models.CharField(max_length=80)), ('postal_code', models.CharField(max_length=10)),
            ('full_address', models.TextField()), ('building_number', models.CharField(max_length=30)), ('unit', models.CharField(blank=True, max_length=20)),
            ('delivery_note', models.TextField(blank=True)), ('is_default', models.BooleanField(default=False)), ('created_at', models.DateTimeField(auto_now_add=True)),
            ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='addresses', to=settings.AUTH_USER_MODEL)),
        ], options={'ordering': ['-is_default', '-created_at']}),
        migrations.CreateModel(name='OTPChallenge', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('mobile', models.CharField(max_length=16)), ('purpose', models.CharField(choices=[('registration','Registration'),('password_recovery','Password recovery')], max_length=24)),
            ('code_hash', models.CharField(max_length=128)), ('expires_at', models.DateTimeField()), ('attempts', models.PositiveSmallIntegerField(default=0)),
            ('consumed_at', models.DateTimeField(blank=True, null=True)), ('verified_at', models.DateTimeField(blank=True, null=True)),
            ('completed_at', models.DateTimeField(blank=True, null=True)), ('source_ip', models.GenericIPAddressField(blank=True, null=True)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
        ]),
        migrations.CreateModel(name='RecoveryGrant', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('token_hash', models.CharField(max_length=64, unique=True)), ('expires_at', models.DateTimeField()),
            ('consumed_at', models.DateTimeField(blank=True, null=True)), ('created_at', models.DateTimeField(auto_now_add=True)),
            ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='recovery_grants', to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddIndex(model_name='otpchallenge', index=models.Index(fields=['mobile','purpose','created_at'], name='accounts_ot_mobile_9b3b2d_idx')),
    ]
