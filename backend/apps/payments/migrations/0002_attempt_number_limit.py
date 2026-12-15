from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[('payments','0001_initial')]
    operations=[migrations.AddConstraint(model_name='paymentattempt',constraint=models.CheckConstraint(condition=models.Q(('attempt_number__gte',1),('attempt_number__lte',3)),name='payment_attempt_number_1_3'))]
