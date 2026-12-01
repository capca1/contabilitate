"""Extrase de cont în PDF: recunoașterea contului și a lunii din text, verificarea față de tranzacțiile din CSV și CSV-ul lunar.

PDF-urile băncii au strat de text, deci nu e nevoie de OCR. Recunoașterea e euristică; când nu reușește, utilizatorul alege
contul și luna manual.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import re
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db.models import Q

from ..models import ContBancar, ExtrasPDF, Potrivire, TranzactieBancara
from . import mapare as mp

IBAN = re.compile(r'\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b')
LUNI = {'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5, 'june': 6, 'july': 7, 'august': 8, 'september': 9,
        'october': 10, 'november': 11, 'december': 12, 'ianuarie': 1, 'februarie': 2, 'martie': 3, 'aprilie': 4, 'mai': 5,
        'iunie': 6, 'iulie': 7, 'septembrie': 9, 'octombrie': 10, 'noiembrie': 11, 'decembrie': 12,
        'ian': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'iun': 6, 'iul': 7, 'aug': 8, 'sep': 9, 'sept': 9, 'oct': 10, 'nov': 11,
        'dec': 12, 'jan': 1, 'jun': 6, 'jul': 7}
DATA_NUM = r'\d{1,2}[./]\d{1,2}[./]\d{4}|\d{4}-\d{2}-\d{2}'
DATA_TXT = r'\d{1,2}\s+[A-Za-zăâîșțşţ]{3,12}\.?\s+\d{4}'
DATA = f'(?:{DATA_NUM}|{DATA_TXT})'
INTERVAL = re.compile(rf'({DATA})\s*(?:to|-|–|—|până la|pana la|la)\s*({DATA})', re.IGNORECASE)
SOLD_FINAL = re.compile(r'(?:closing balance|sold final|sold la sf[aâ]r[sș]it(?:ul perioadei)?|balance at the end)'
                        r'[^\d\-(]{0,40}([-(]?\s?[\d.,\s]*\d[)]?)', re.IGNORECASE)


def hash_continut(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def text_pdf(continut: bytes) -> str:
    from pypdf import PdfReader
    try:
        return '\n'.join((p.extract_text() or '') for p in PdfReader(io.BytesIO(continut)).pages)
    except Exception:
        return ''


def _data(text: str) -> dt.date | None:
    text = text.strip().rstrip('.')
    m = re.fullmatch(r'(\d{1,2})\s+([A-Za-zăâîșțşţ]{3,12})\.?\s+(\d{4})', text)
    if m:
        luna = LUNI.get(m.group(2).lower())
        try:
            return dt.date(int(m.group(3)), luna, int(m.group(1))) if luna else None
        except ValueError:
            return None
    return mp.parse_data(text.replace('/', '.'))


def perioada(text: str) -> tuple[dt.date | None, dt.date | None]:
    """Intervalul din antet („1 October 2026 to 31 October 2026", „01.10.2026 - 31.10.2026"); altfel min/max al datelor din text."""
    for m in INTERVAL.finditer(text[:4000]):
        a, b = _data(m.group(1)), _data(m.group(2))
        if a and b and a <= b and (b - a).days <= 400:
            return a, b
    date = [d for d in (_data(x) for x in re.findall(DATA, text)) if d]
    return (min(date), max(date)) if date else (None, None)


def luna_din_perioada(start: dt.date | None, end: dt.date | None) -> dt.date | None:
    if not start or not end:
        return None
    mijloc = start + (end - start) / 2
    return mijloc.replace(day=1)


def sold_final(text: str) -> Decimal | None:
    gasit = SOLD_FINAL.findall(text)
    return mp.parse_suma(gasit[-1]) if gasit else None


def cont_din_text(firma, text: str) -> ContBancar | None:
    compact = re.sub(r'\s+', '', text).upper()
    conturi = list(ContBancar.objects.filter(firma=firma))
    gasite = [c for c in conturi if c.iban in compact]
    return gasite[0] if len(gasite) == 1 else None


def verifica(cont: ContBancar, luna: dt.date, sold: Decimal | None) -> tuple[str, str]:
    """Compară PDF-ul cu tranzacțiile importate din CSV pentru aceeași lună."""
    tr = tranzactii_decontate(cont, luna)
    nr = tr.count()
    if not nr:
        return 'neverificat', 'Nu există tranzacții importate din CSV pentru luna aceasta: importă și extrasul CSV.'
    if sold is None:
        return 'neverificat', f'{nr} tranzacții în CSV; soldul final nu a putut fi citit din PDF.'
    cu_sold = tr.exclude(sold__isnull=True).order_by('-data', '-ordine', '-id').first()
    if not cu_sold:
        return 'neverificat', f'{nr} tranzacții în CSV, fără coloană de sold pentru comparație.'
    if abs(cu_sold.sold - sold) <= Decimal('0.01'):
        return 'ok', f'Soldul final {sold} concordă cu CSV ({nr} tranzacții).'
    return 'neconcordant', f'Soldul final din PDF ({sold}) diferă de cel din CSV ({cu_sold.sold}): verifică importul sau PDF-ul.'


def analizeaza(firma, nume: str, continut: bytes) -> dict:
    """{cont, luna, start, end, sold, text} — câmpurile nerecunoscute rămân None."""
    text = text_pdf(continut)
    start, end = perioada(text)
    return {'cont': cont_din_text(firma, text), 'luna': luna_din_perioada(start, end), 'start': start, 'end': end,
            'sold': sold_final(text), 'text': text}


class EroareExtras(Exception):
    pass


def salveaza(firma, nume: str, continut: bytes, cont: ContBancar | None = None, luna: dt.date | None = None, user=None) -> ExtrasPDF:
    if not nume.lower().endswith('.pdf') or not continut.startswith(b'%PDF'):
        raise EroareExtras(f'„{nume}” nu este un fișier PDF.')
    h = hash_continut(continut)
    if ExtrasPDF.objects.filter(firma=firma, hash_fisier=h).exists():
        raise EroareExtras(f'„{nume}” a fost deja încărcat.')
    a = analizeaza(firma, nume, continut)
    cont = cont or a['cont']
    luna = luna or a['luna']
    if not cont or not luna:
        lipsa = 'contul' if not cont else 'luna'
        raise EroareExtras(f'Nu am putut recunoaște {lipsa} din „{nume}”: alege-l manual.')
    verificare, mesaj = verifica(cont, luna, a['sold'])
    e = ExtrasPDF(firma=firma, cont=cont, luna=luna.replace(day=1), nume_original=nume[:255], hash_fisier=h,
                  perioada_start=a['start'], perioada_end=a['end'], sold_final=a['sold'], verificare=verificare,
                  mesaj=mesaj, incarcat_de=user if getattr(user, 'pk', None) else None)
    e.fisier.save(nume, ContentFile(continut), save=False)
    e.save()
    return e


def reverifica(firma, luna: dt.date) -> None:
    """După un import CSV nou, reface verificarea PDF-urilor lunii."""
    for e in ExtrasPDF.objects.filter(firma=firma, luna=luna):
        e.verificare, e.mesaj = verifica(e.cont, e.luna, e.sold_final)
        e.save(update_fields=['verificare', 'mesaj'])


def _urmatoarea(luna: dt.date) -> dt.date:
    return (luna.replace(day=28) + dt.timedelta(days=4)).replace(day=1)


def tranzactii_decontate(cont: ContBancar, luna: dt.date):
    """Tranzacțiile din extrasul băncii pe luna dată (după data decontării) — cele pe care le conține PDF-ul."""
    return TranzactieBancara.objects.filter(cont=cont, data__gte=luna, data__lt=_urmatoarea(luna)).order_by('data', 'ordine', 'id')


def tranzactii_luna(cont: ContBancar, luna: dt.date):
    """Pentru CSV-ul din dosar: decontate în lună + efectuate în lună (chiar dacă decontate în luna următoare)."""
    return (TranzactieBancara.objects.filter(cont=cont)
            .filter(Q(data__gte=luna, data__lt=_urmatoarea(luna)) |
                    Q(data_efectuarii__gte=luna, data_efectuarii__lt=_urmatoarea(luna)))
            .order_by('data', 'ordine', 'id'))


def conturi_cu_tranzactii(firma, luna: dt.date):
    """Conturi cu mișcări în extrasul lunii (decontate) — pentru ele trebuie încărcat PDF-ul băncii."""
    return ContBancar.objects.filter(firma=firma, tranzactii__data__gte=luna, tranzactii__data__lt=_urmatoarea(luna)).distinct()


def conturi_pentru_dosar(firma, luna: dt.date):
    """Conturi cu mișcări decontate sau efectuate în lună (pentru CSV-ul din dosar)."""
    return ContBancar.objects.filter(firma=firma).filter(
        Q(tranzactii__data__gte=luna, tranzactii__data__lt=_urmatoarea(luna)) |
        Q(tranzactii__data_efectuarii__gte=luna, tranzactii__data_efectuarii__lt=_urmatoarea(luna))).distinct()


def _nota_luna(t: TranzactieBancara, luna: dt.date) -> str:
    if not t.luna_diferita:
        return ''
    in_luna_efectuarii = t.data_efectuarii.year == luna.year and t.data_efectuarii.month == luna.month
    if in_luna_efectuarii:
        return (f'efectuată {t.data_efectuarii:%d.%m.%Y}, decontată {t.data:%d.%m.%Y} '
                f'(apare în extrasul băncii din {t.data:%Y-%m}); aparține acestei luni contabile')
    return (f'efectuată {t.data_efectuarii:%d.%m.%Y}, decontată {t.data:%d.%m.%Y}; '
            f'aparține lunii contabile {t.data_efectuarii:%Y-%m}')


def csv_luna(cont: ContBancar, luna: dt.date) -> bytes:
    """CSV normalizat al lunii, cu documentele asociate fiecărei mișcări (legătura plată ↔ document)."""
    out = io.StringIO()
    w = csv.writer(out, delimiter=';')
    w.writerow(['Data decontarii', 'Data efectuarii', 'Suma', 'Moneda', 'Descriere', 'Contraparte', 'IBAN contraparte',
                'Referinta', 'Sold', 'Stare', 'Documente asociate', 'Nota'])
    tr = list(tranzactii_luna(cont, luna))
    legate = {}
    for p in Potrivire.objects.filter(tranzactie__in=tr, confirmata=True).select_related(
            'document_spv', 'factura__client', 'document_contabil'):
        legate.setdefault(p.tranzactie_id, []).append(p.eticheta + (f' ({p.suma})' if p.suma is not None else ''))
    for t in tr:
        w.writerow([t.data.isoformat(), t.data_efectuarii.isoformat() if t.data_efectuarii else '', t.suma, t.moneda,
                    ' '.join((t.descriere or '').split()), t.contrapartida, t.iban_contrapartida, t.referinta,
                    t.sold if t.sold is not None else '', t.get_stare_display(), ' | '.join(legate.get(t.pk, [])),
                    _nota_luna(t, luna)])
    return ('\ufeff' + out.getvalue()).encode('utf-8')
