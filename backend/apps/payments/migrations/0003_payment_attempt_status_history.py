from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def backfill_current_payment_states(apps, schema_editor):
    PaymentAttempt = apps.get_model('payments', 'PaymentAttempt')
    History = apps.get_model('payments', 'PaymentAttemptStatusHistory')
    batch = []
    for attempt in PaymentAttempt.objects.all().iterator():
        batch.append(History(
            attempt_id=attempt.pk,
            previous_status='',
            new_status=attempt.status,
            reason='Initial state snapshot created by payment status audit migration; earlier transitions were not recorded.',
        ))
        if len(batch) >= 500:
            History.objects.bulk_create(batch)
            batch = []
    if batch:
        History.objects.bulk_create(batch)


class Migration(migrations.Migration):
    dependencies = [
        ('payments', '0002_attempt_number_limit'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='PaymentAttemptStatusHistory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('previous_status', models.CharField(blank=True, max_length=32)),
                ('new_status', models.CharField(max_length=32)),
                ('reason', models.CharField(max_length=255)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ('attempt', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='status_history', to='payments.paymentattempt')),
            ],
            options={'ordering': ['created_at', 'pk']},
        ),
        migrations.RunPython(backfill_current_payment_states, migrations.RunPython.noop),
    ]
