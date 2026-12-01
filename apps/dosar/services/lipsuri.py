"""Ce conține dosarul unei luni și ce lipsește.

Aplicația poate afirma lipsuri doar acolo unde există o urmă: extrasul lunii, documente recurente
declarate, facturi emise netrimise la ANAF, facturi primite încă nedescărcate. Plățile din extrase
fără document se adaugă când modulul de extrase bancare existe (cheia `banca:<id>`).
"""
from __future__ import annotations

import calendar
import datetime as dt

from django.db.models import Q

from apps.efactura.models import DocumentSPV
from apps.facturare.models import Factura

from ..models import DocumentContabil, Justificare, Recurenta


def prima_zi(an: int, luna: int) -> dt.date:
    return dt.date(an, luna, 1)


def ultima_zi(luna: dt.date) -> dt.date:
    return dt.date(luna.year, luna.month, calendar.monthrange(luna.year, luna.month)[1])


def parse_luna(text: str | None) -> dt.date:
    """'2026-10' → 2026-10-01; gol sau invalid → luna curentă."""
    try:
        a, m = (text or '').split('-')
        return dt.date(int(a), int(m), 1)
    except (ValueError, TypeError):
        azi = dt.date.today()
        return dt.date(azi.year, azi.month, 1)


def luna_anterioara(luna: dt.date) -> dt.date:
    return (luna - dt.timedelta(days=1)).replace(day=1)


def luna_urmatoare(luna: dt.date) -> dt.date:
    return (ultima_zi(luna) + dt.timedelta(days=1))


def emise_in_luna(firma, luna):
    """Facturi emise în lună; cele trimise pe mediul de test nu intră în dosar."""
    return (Factura.objects.filter(firma=firma, emisa=True,
                                   data_emitere__range=(luna, ultima_zi(luna)))
            .exclude(mediu_trimitere='test').select_related('client', 'serie').order_by('data_emitere', 'numar'))


def primite_in_luna(firma, luna):
    interval = (luna, ultima_zi(luna))
    return (DocumentSPV.objects.filter(firma=firma, tip__icontains='PRIMITA')
            .filter(Q(data_emitere__range=interval) | Q(data_emitere__isnull=True, data_creare__date__range=interval))
            .order_by('data_emitere', 'id'))


def incarcate_in_luna(firma, luna):
    return DocumentContabil.objects.filter(firma=firma, luna=luna)


def incarcate_pentru_pachet(firma, luna):
    """Documentele lunii + cele (nu extrase) alocate plăților din lună, chiar dacă sunt datate în altă lună."""
    interval = (luna, ultima_zi(luna))
    legate = (~Q(tip='extras')) & Q(potriviri__confirmata=True) & (
        Q(potriviri__tranzactie__data_efectuarii__range=interval) |
        Q(potriviri__tranzactie__data_efectuarii__isnull=True, potriviri__tranzactie__data__range=interval))
    return DocumentContabil.objects.filter(firma=firma).filter(Q(luna=luna) | legate).distinct()


def _recurenta_acoperita(rec: Recurenta, primite, incarcate) -> bool:
    if rec.cif and primite.filter(furnizor_cif=rec.cif).exists():
        return True
    if primite.filter(furnizor_nume__icontains=rec.partener).exists():
        return True
    return incarcate.filter(partener__icontains=rec.partener).exists()


def analizeaza(firma, luna: dt.date) -> dict:
    emise = list(emise_in_luna(firma, luna))
    primite = primite_in_luna(firma, luna)
    incarcate = incarcate_in_luna(firma, luna)

    lipsuri = []
    from apps.banca.models import ExtrasPDF
    from apps.banca.services import extras_pdf as ep
    conturi_luna = list(ep.conturi_cu_tranzactii(firma, luna))
    if conturi_luna:
        cu_pdf = set(ExtrasPDF.objects.filter(firma=firma, luna=luna).values_list('cont_id', flat=True))
        for c in conturi_luna:
            if c.pk not in cu_pdf:
                lipsuri.append({'cheie': f'extras_pdf:{c.pk}', 'gravitate': 'lipsa',
                                'titlu': f'Extrasul PDF {c.get_banca_display()} {c.iban_scurt} ({c.moneda})',
                                'detaliu': 'Există tranzacții importate din CSV, dar extrasul PDF al băncii nu a fost încărcat.',
                                'link': '/banca/extrase-pdf/'})
    elif not incarcate.filter(tip='extras').exists():
        lipsuri.append({'cheie': 'extras', 'gravitate': 'lipsa', 'titlu': 'Extrasul de cont al lunii',
                        'detaliu': 'Nu a fost încărcat niciun extras pentru această lună.'})
    for rec in Recurenta.objects.filter(firma=firma, activa=True):
        if not _recurenta_acoperita(rec, primite, incarcate):
            lipsuri.append({'cheie': f'rec:{rec.pk}', 'gravitate': 'lipsa', 'titlu': f'Document de la {rec.partener}',
                            'detaliu': (rec.descriere or 'Document recurent') + ' — nu apare în luna aceasta.'})
    for f in emise:
        if f.stare_anaf in ('netrimisa', 'eroare', 'nok'):
            stare = {'netrimisa': 'netrimisă', 'eroare': 'cu eroare la transmitere', 'nok': 'respinsă de ANAF'}[f.stare_anaf]
            lipsuri.append({'cheie': f'fact:{f.pk}', 'gravitate': 'atentie', 'titlu': f'Factura {f.numar_complet} {stare}',
                            'detaliu': 'Factura emisă nu este validată la ANAF.'})
    from apps.banca.models import TranzactieBancara
    fara_doc = TranzactieBancara.objects.in_luna_contabila(luna).filter(firma=firma, stare__in=['nepotrivita', 'partiala'], suma__lt=0)
    nr_fara = fara_doc.count()
    if nr_fara:
        from apps.banca.services.alocare import nealocat
        total = sum(nealocat(t) if t.stare == 'partiala' else abs(t.suma) for t in fara_doc[:500])
        lipsuri.append({'cheie': 'banca_fara_document', 'gravitate': 'lipsa',
                        'titlu': f'{nr_fara} plăți bancare fără document',
                        'detaliu': f'Plăți în valoare de {total:.2f} din extrasele bancare nu au factură sau chitanță asociată.',
                        'link': f'/banca/tranzactii/?stare=nepotrivita&dir=plati&luna={luna:%Y-%m}'})
    nedescarcate = primite.filter(stare__in=['nou', 'eroare']).count()
    if nedescarcate:
        lipsuri.append({'cheie': 'spv_nedescarcate', 'gravitate': 'atentie',
                        'titlu': f'{nedescarcate} facturi primite nedescărcate din ANAF',
                        'detaliu': 'Sincronizează și descarcă documentele din meniul Documente ANAF.'})

    justificate = {j.cheie: j for j in Justificare.objects.filter(firma=firma, luna=luna)}
    for l in lipsuri:
        j = justificate.get(l['cheie'])
        l['justificata'] = bool(j)
        l['motiv'] = j.motiv if j else ''
    deschise = [l for l in lipsuri if not l['justificata']]
    return {
        'luna': luna, 'emise': emise, 'primite': primite, 'incarcate': incarcate, 'pentru_pachet': incarcate_pentru_pachet(firma, luna), 'lipsuri': lipsuri,
        'lipsuri_deschise': len(deschise),
        'complet': not deschise,
    }
