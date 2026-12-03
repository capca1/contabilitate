from django.db import migrations

from apps.contabilitate.seed_plan import asigura_plan_general


def completeaza_plan(apps, schema_editor):
    ContContabil = apps.get_model('contabilitate', 'ContContabil')
    asigura_plan_general(ContContabil)


class Migration(migrations.Migration):

    dependencies = [
        ('contabilitate', '0002_seed_plan_general'),
    ]

    operations = [
        migrations.RunPython(completeaza_plan, migrations.RunPython.noop),
    ]
