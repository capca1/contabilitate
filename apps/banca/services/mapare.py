"""Maparea coloanelor unui extras pe câmpurile registrului unificat + interpretarea valorilor.

Sinonimele acoperă română și engleză (Revolut / ING / alte bănci). Ordinea contează: primul sinonim
potrivit câștigă, iar o coloană nu se folosește pentru două câmpuri.
"""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation

from .citire import normalizeaza

# (cheie, etichetă, descriere scurtă)
CAMPURI = [
    ('data', 'Data tranzacției (decontare)', True),
    ('data_efectuarii', 'Data efectuării (opțional)', False),
    ('descriere', 'Descriere / detalii', True),
    ('suma', 'Sumă (cu semn)', False),
    ('debit', 'Debit (plăți)', False),
    ('credit', 'Credit (încasări)', False),
    ('moneda', 'Monedă', False),
    ('sold', 'Sold după tranzacție', False),
    ('iban_cont', 'IBAN-ul contului (din fișier)', False),
    ('contrapartida', 'Contraparte (nume)', False),
    ('contrapartida2', 'Contraparte (nume) — alternativ', False),
    ('iban_contrapartida', 'IBAN contraparte', False),
    ('iban_contrapartida2', 'IBAN contraparte — alternativ', False),
    ('cui_contrapartida', 'CUI contraparte', False),
    ('referinta', 'Referință', False),
    ('id_extern', 'ID tranzacție (bancă)', False),
    ('comision', 'Comision', False),
    ('tip', 'Tip tranzacție', False),
    ('stare_banca', 'Stare (bancă)', False),
]

SINONIME = {
    'data': ['date completed utc', 'completed date', 'book date', 'data tranzactiei', 'data operatiunii', 'data procesarii',
             'data contabilizarii', 'booking date', 'posting date', 'transaction date', 'data', 'date',
             'date started utc', 'started date'],
    'data_efectuarii': ['date started utc', 'started date', 'data initierii', 'data efectuarii', 'data initiere',
                        'execution date', 'transaction initiated', 'initiated date'],
    'descriere': ['description', 'detalii tranzactie', 'detalii operatiune', 'detalii', 'descriere', 'explicatii',
                  'narrative', 'details', 'transaction details'],
    'suma': ['amount', 'suma', 'valoare', 'sum', 'value'],
    'debit': ['debit', 'debite', 'plati', 'money out', 'paid out', 'withdrawals', 'retrageri'],
    'credit': ['credit', 'credite', 'incasari', 'money in', 'paid in', 'deposits', 'depuneri'],
    'moneda': ['payment currency', 'currency', 'moneda', 'valuta'],
    'sold': ['balance after transaction', 'balance', 'sold final', 'sold contabil', 'sold', 'closing balance'],
    'iban_cont': ['international account number', 'account number', 'iban cont', 'cont curent', 'account iban',
                  'numar cont', 'cont'],
    'contrapartida': ['beneficiary name', 'counterparty s name', 'nume beneficiar', 'beneficiar', 'beneficiary',
                      'nume ordonator', 'contrapartida', 'counterparty', 'partener'],
    'contrapartida2': ['sender name', 'nume platitor', 'platitor'],
    'iban_contrapartida': ['beneficiary iban', 'counterparty s account', 'iban beneficiar', 'iban contrapartida',
                           'cont beneficiar', 'counterparty iban', 'iban partener'],
    'iban_contrapartida2': ['sender account', 'iban platitor', 'iban ordonator'],
    'cui_contrapartida': ['cui counterparty', 'cui contrapartida', 'cui partener', 'cif contrapartida', 'cui'],
    'referinta': ['reference', 'referinta', 'payment reference', 'nr document', 'numar document'],
    'id_extern': ['transaction id', 'id tranzactie', 'nr tranzactie', 'tx id', 'id'],
    'comision': ['fee', 'comision', 'taxa', 'fees'],
    'tip': ['type', 'transaction type', 'tip tranzactie', 'tip operatiune', 'tip', 'product'],
    'stare_banca': ['state', 'status', 'stare'],
}

# Cuvinte care apar în antetul unui extras (detectarea rândului de antet).
CUVINTE_ANTET = ['data', 'date', 'descri', 'detalii', 'descr', 'suma', 'amount', 'debit', 'credit', 'sold', 'balance',
                 'currency', 'moneda', 'valuta', 'beneficiar', 'beneficiary', 'referinta', 'reference', 'type', 'tip']

TIPURI_COMISION = {'fee', 'service fee', 'interest adjustment', 'comision', 'dobanda', 'taxa', 'card fee'}

STARI_IGNORATE = {'declined', 'failed', 'reverted', 'cancelled', 'canceled', 'refuzat', 'anulat', 'esuat', 'pending'}


def ghiceste(antet: list) -> dict:
    """{cheie: index_coloană} propus automat pe baza antetului."""
    norm = [normalizeaza(a) for a in antet]
    folosite: set[int] = set()
    mapare: dict[str, int] = {}
    for cheie, _, _ in CAMPURI:
        for sin in SINONIME[cheie]:
            idx = next((i for i, n in enumerate(norm) if n == sin and i not in folosite), None)
            if idx is not None:
                mapare[cheie] = idx
                folosite.add(idx)
                break
    # „suma" vs. „debit/credit": dacă există debit și credit, suma cu semn nu mai e necesară
    if 'debit' in mapare and 'credit' in mapare and 'suma' in mapare:
        mapare.pop('suma')
    return mapare


# ── interpretarea valorilor ──────────────────────────────────────────────

_FORMATE_DATA = ['%d.%m.%Y %H:%M:%S', '%d.%m.%Y %H:%M', '%d.%m.%Y', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M',
                 '%Y-%m-%d', '%d/%m/%Y %H:%M:%S', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d', '%d %b %Y', '%d %B %Y',
                 '%b %d, %Y', '%m/%d/%Y']


def parse_data(val) -> dt.date | None:
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    s = str(val or '').strip()
    if not s:
        return None
    s = s.replace('T', ' ').split('+')[0].split('Z')[0].strip()
    for fmt in _FORMATE_DATA:
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # ultimă încercare: doar partea de dată dintr-un timestamp
    for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%d/%m/%Y'):
        try:
            return dt.datetime.strptime(s.split(' ')[0], fmt).date()
        except ValueError:
            continue
    return None


def parse_suma(val) -> Decimal | None:
    """Interpretează `1.234,56`, `1,234.56`, `(100.00)`, `-12,5 RON`, numere native. None dacă e gol/ilizibil."""
    if val is None or val == '':
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val)).quantize(Decimal('0.01'))
    s = str(val).strip().replace(' ', ' ').replace('−', '-')
    if not s:
        return None
    neg = s.startswith('(') and s.endswith(')') or s.endswith('-') or s.startswith('-')
    s = re.sub(r'[^0-9.,]', '', s)
    if not s:
        return None
    if ',' in s and '.' in s:
        dec = ',' if s.rfind(',') > s.rfind('.') else '.'
        mii = '.' if dec == ',' else ','
        s = s.replace(mii, '').replace(dec, '.')
    elif ',' in s:
        s = s.replace(',', '') if re.fullmatch(r'\d{1,3}(,\d{3})+', s) else s.replace(',', '.')
    elif s.count('.') > 1 or re.fullmatch(r'\d{1,3}\.\d{3}', s):
        s = s.replace('.', '')
    try:
        v = Decimal(s).quantize(Decimal('0.01'))
    except InvalidOperation:
        return None
    return -v if neg else v


def valideaza_mapare(mapare: dict) -> str:
    """Mesaj de eroare (gol dacă e în regulă)."""
    if 'data' not in mapare:
        return 'Alege coloana cu data tranzacției.'
    if 'suma' not in mapare and not ('debit' in mapare or 'credit' in mapare):
        return 'Alege coloana cu suma sau coloanele Debit / Credit.'
    return ''


# Referințe de tranzacție din textul detaliilor (ING nu are coloană de ID): folosite pentru deduplicare.
import re as _re  # noqa: E402

_REF_PATTERNS = [_re.compile(r'Bank reference ([0-9a-f]{8}-[0-9a-f-]{27})', _re.I),
                 _re.compile(r'Instant reference:?\s*(\d{10,})', _re.I),
                 _re.compile(r'Internal reference:?\s*(\d{6,})', _re.I)]


def referinta_din_detalii(text: str) -> str:
    for p in _REF_PATTERNS:
        m = p.search(text or '')
        if m:
            return m.group(1)
    return ''


def banca_dupa_iban(iban: str) -> str:
    """Banca probabilă după codul din IBAN (RO##BBBB…)."""
    cod = (iban or '')[4:8].upper()
    return {'INGB': 'ing', 'REVO': 'revolut'}.get(cod, 'alta')
