"""Importul unui extras: aplică maparea pe rânduri, normalizează valorile, deduplică și salvează."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from decimal import Decimal

from ..models import ImportExtras, TranzactieBancara
from . import citire, mapare as mp

_IBAN = re.compile(r'\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b')


def hash_continut(continut: bytes) -> str:
    return hashlib.sha256(continut).hexdigest()


def _val(rand, mapare, cheie):
    i = mapare.get(cheie)
    if i is None or i >= len(rand):
        return ''
    return rand[i]


def _text(v) -> str:
    return '' if v is None else str(v).strip()


def _cheie_baza(cont_pk, t: dict) -> str:
    if t['id_extern']:
        brut = f'{cont_pk}|id|{t["id_extern"]}'
    else:
        brut = '|'.join(str(x) for x in (cont_pk, t['data'], t['suma'], t['moneda'], t['descriere'], t['referinta'],
                                         t['sold'] if t['sold'] is not None else ''))
    return hashlib.sha1(brut.encode('utf-8')).hexdigest()


def _primul(rand, mapare, *chei):
    for k in chei:
        v = _text(_val(rand, mapare, k))
        if v:
            return v
    return ''


def normalizeaza_randuri(tabel: citire.Tabel, mapare: dict, moneda_implicita: str = 'RON') -> tuple[list[dict], int]:
    """(tranzacții normalizate, rânduri sărite). Sare rândurile fără dată/sumă (sold inițial/final), stările anulate."""
    rezultate, sarite = [], 0
    for rand in tabel.randuri:
        data = mp.parse_data(_val(rand, mapare, 'data'))
        if 'suma' in mapare:
            suma = mp.parse_suma(_val(rand, mapare, 'suma'))
        else:
            debit = mp.parse_suma(_val(rand, mapare, 'debit')) or Decimal('0')
            credit = mp.parse_suma(_val(rand, mapare, 'credit')) or Decimal('0')
            suma = (credit - abs(debit)) if (debit or credit) else None
        stare = mp.normalizeaza(_val(rand, mapare, 'stare_banca'))
        if data is None or suma is None or stare in mp.STARI_IGNORATE:
            sarite += 1
            continue
        descriere = _text(_val(rand, mapare, 'descriere'))
        contra_iban = re.sub(r'\s+', '', _primul(rand, mapare, 'iban_contrapartida', 'iban_contrapartida2')).upper()
        if not contra_iban:
            g = _IBAN.search(re.sub(r'\s+', '', descriere).upper())
            contra_iban = g.group(0) if g else ''
        cui = re.sub(r'\D', '', _text(_val(rand, mapare, 'cui_contrapartida')))
        moneda = (_text(_val(rand, mapare, 'moneda')) or moneda_implicita).upper()[:3]
        id_extern = _text(_val(rand, mapare, 'id_extern'))[:100] or mp.referinta_din_detalii(descriere)
        t = {
            'iban_cont': re.sub(r'\s+', '', _text(_val(rand, mapare, 'iban_cont'))).upper(),
            'data': data, 'data_efectuarii': _data_efectuarii(rand, mapare, data), 'suma': suma, 'moneda': moneda, 'descriere': descriere,
            'contrapartida': _primul(rand, mapare, 'contrapartida', 'contrapartida2')[:255],
            'iban_contrapartida': contra_iban[:34], 'cui_contrapartida': cui[:12],
            'referinta': _text(_val(rand, mapare, 'referinta'))[:255], 'id_extern': id_extern,
            'tip': _text(_val(rand, mapare, 'tip'))[:60],
            'comision': mp.parse_suma(_val(rand, mapare, 'comision')),
            'sold': mp.parse_suma(_val(rand, mapare, 'sold')),
            'brut': {tabel.antet[i]: _json(v) for i, v in enumerate(rand) if i < len(tabel.antet) and v != ''},
        }
        rezultate.append(t)
    return rezultate, sarite


def _data_efectuarii(rand, mapare, data):
    """Data efectuării, numai dacă există în fișier și diferă de decontare."""
    d = mp.parse_data(_val(rand, mapare, 'data_efectuarii'))
    return d if d and d != data else None


def _json(v):
    try:
        json.dumps(v)
        return v
    except TypeError:
        return str(v)


def conturi_din_fisier(tabel: citire.Tabel, mapare: dict) -> list[tuple[str, int]]:
    """[(IBAN, nr. tranzacții)] când fișierul indică contul pe fiecare rând (coloana „IBAN-ul contului")."""
    if 'iban_cont' not in mapare:
        return []
    randuri, _ = normalizeaza_randuri(tabel, mapare)
    return sorted(Counter(t['iban_cont'] for t in randuri if t['iban_cont']).items())


def _cont_pentru(firma, iban: str, moneda: str):
    from ..models import ContBancar
    cont, _ = ContBancar.objects.get_or_create(
        firma=firma, iban=iban, defaults={'banca': mp.banca_dupa_iban(iban), 'moneda': moneda or 'RON'})
    return cont


def importa(imp: ImportExtras, tabel: citire.Tabel, mapare: dict, cont, user=None, firma=None) -> dict:
    """Importă tranzacțiile. `cont=None` = contul se ia de pe fiecare rând (coloana IBAN-ul contului); conturile
    care nu există se creează. Rândurile deja existente (aceeași cheie) se numără ca duplicate."""
    eroare = mp.valideaza_mapare(mapare)
    if eroare:
        raise ValueError(eroare)
    firma = firma or imp.firma
    randuri, sarite = normalizeaza_randuri(tabel, mapare, cont.moneda if cont else 'RON')
    if cont is None and not all(t['iban_cont'] for t in randuri):
        raise ValueError('Coloana „IBAN-ul contului" are rânduri goale; alege contul manual.')
    conturi: dict[str, object] = {}
    aparitii: Counter = Counter()
    de_creat = []
    descrescator = len(randuri) > 1 and randuri[0]['data'] > randuri[-1]['data']      # ex. Revolut: cele mai noi primele
    for i, t in enumerate(randuri):
        t['ordine'] = len(randuri) - i if descrescator else i + 1
        c = cont or conturi.setdefault(t['iban_cont'], _cont_pentru(firma, t['iban_cont'], t['moneda']))
        t['cont'] = c
        baza = _cheie_baza(c.pk, t)
        aparitii[baza] += 1
        t['cheie_dedup'] = f'{baza}#{aparitii[baza]}'
        de_creat.append(t)
    existente = set(TranzactieBancara.objects.filter(cheie_dedup__in=[t['cheie_dedup'] for t in de_creat])
                    .values_list('cont_id', 'cheie_dedup'))
    noi = [t for t in de_creat if (t['cont'].pk, t['cheie_dedup']) not in existente]
    TranzactieBancara.objects.bulk_create(
        [TranzactieBancara(firma=firma, cont=t['cont'], import_extras=imp,
                           **{k: v for k, v in t.items() if k not in ('cont', 'iban_cont')}) for t in noi],
        batch_size=500, ignore_conflicts=True)
    date = [t['data'] for t in de_creat]
    folosite = list(conturi.values()) or ([cont] if cont else [])
    imp.cont = folosite[0] if len(folosite) == 1 else None
    imp.stare, imp.eroare = 'importat', ''
    imp.nr_randuri, imp.nr_noi = len(tabel.randuri), len(noi)
    imp.nr_duplicate, imp.nr_sarite = len(de_creat) - len(noi), sarite
    imp.data_start, imp.data_end = (min(date), max(date)) if date else (None, None)
    imp.importat_de = user if getattr(user, 'pk', None) else None
    imp.save()
    profil = {k: int(v) for k, v in mapare.items()}
    for c in folosite:
        c.profil_import = profil
        c.save(update_fields=['profil_import'])
    return {'noi': len(noi), 'duplicate': len(de_creat) - len(noi), 'sarite': sarite,
            'conturi': [(c.iban, sum(1 for t in noi if t['cont'].pk == c.pk)) for c in folosite]}
