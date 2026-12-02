from django.db import migrations

CAT_ROL = {
    'salariu': 'salariat',
    'avans_salariu': 'salariat',
    'avans_decontare': 'salariat',
    'indemnizatie_mandat': 'administrator',
    'imprumut_asociat': 'asociat',
    'dobanda_asociat': 'asociat',
    'dividende': 'asociat',
    'capital_social': 'asociat',
    'cheltuieli_personal': 'general',
    'alte': 'general',
}


def populare_roluri(apps, schema_editor):
    Persoana = apps.get_model('persoane', 'Persoana')
    RolPersoana = apps.get_model('persoane', 'RolPersoana')
    MiscareSold = apps.get_model('persoane', 'MiscareSold')

    for p in Persoana.objects.all():
        txt = (p.roluri or '').lower()
        gasite = []
        if 'salariat' in txt or 'angajat' in txt:
            gasite.append('salariat')
        if 'admin' in txt or 'mandat' in txt or 'director' in txt:
            gasite.append('administrator')
        if 'asociat' in txt or 'actionar' in txt or 'acționar' in txt:
            gasite.append('asociat')
        for r in gasite:
            RolPersoana.objects.get_or_create(persoana=p, rol=r, defaults={'activ': True})

    for m in MiscareSold.objects.filter(rol=''):
        m.rol = CAT_ROL.get(m.categorie, 'general')
        m.save(update_fields=['rol'])


class Migration(migrations.Migration):

    dependencies = [
        ('persoane', '0002_miscaresold_rol_persoana_cnp_and_more'),
    ]

    operations = [
        migrations.RunPython(populare_roluri, migrations.RunPython.noop),
    ]
