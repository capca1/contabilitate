from django.db import migrations

from apps.contabilitate.seed_plan import asigura_plan_general


def incarca_plan(apps, schema_editor):
    ContContabil = apps.get_model('contabilitate', 'ContContabil')
    asigura_plan_general(ContContabil)


class Migration(migrations.Migration):

    dependencies = [
        ('contabilitate', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(incarca_plan, migrations.RunPython.noop),
    ]
