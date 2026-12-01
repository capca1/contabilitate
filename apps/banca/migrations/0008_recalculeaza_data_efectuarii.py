"""Recalculează `data_efectuarii` pentru tranzacțiile existente din datele brute salvate la import (`brut`).

Modifică doar câmpul nou; nu atinge `data`, `Potrivire`, alocările sau stările, deci legăturile cu documentele rămân neschimbate.
"""
import datetime as dt
import re

from django.db import migrations

SINONIME = {'date started utc', 'started date', 'data initierii', 'data efectuarii', 'data initiere',
            'execution date', 'transaction initiated', 'initiated date'}
FORMATE = ('%Y-%m-%d', '%d.%m.%Y', '%d/%m/%Y', '%d-%m-%Y')


def _norm(cheie: str) -> str:
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', str(cheie).lower()).split())


def _data(val):
    text = str(val or '').strip().replace('T', ' ').split(' ')[0]
    for f in FORMATE:
        try:
            return dt.datetime.strptime(text, f).date()
        except ValueError:
            continue
    return None


def recalculeaza(apps, schema_editor):
    T = apps.get_model('banca', 'TranzactieBancara')
    de_salvat = []
    for t in T.objects.exclude(brut={}).only('id', 'data', 'brut', 'data_efectuarii').iterator(chunk_size=500):
        d = next((_data(v) for k, v in t.brut.items() if _norm(k) in SINONIME and _data(v)), None)
        d = d if d and d != t.data else None
        if d != t.data_efectuarii:
            t.data_efectuarii = d
            de_salvat.append(t)
    T.objects.bulk_update(de_salvat, ['data_efectuarii'], batch_size=500)


class Migration(migrations.Migration):
    dependencies = [('banca', '0007_data_efectuarii')]
    operations = [migrations.RunPython(recalculeaza, migrations.RunPython.noop)]
