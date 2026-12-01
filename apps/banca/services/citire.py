"""Citirea fișierelor de extras (CSV / XLSX) într-un tabel brut: antet detectat + rânduri.

Nu știe nimic despre bănci: detectează codarea, separatorul și rândul de antet. Maparea coloanelor
și interpretarea valorilor sunt în `mapare.py` / `importer.py`.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field

IBAN_RO = re.compile(r'RO\d{2}[A-Z]{4}[A-Z0-9]{16}')
CODARI = ('utf-8-sig', 'utf-8', 'cp1250', 'cp1252', 'latin-1')


class EroareFisier(ValueError):
    """Fișier ilizibil sau în format neacceptat."""


@dataclass
class Tabel:
    antet: list = field(default_factory=list)          # numele coloanelor (str)
    randuri: list = field(default_factory=list)        # liste de valori brute
    randuri_inainte: list = field(default_factory=list)  # rândurile de deasupra antetului (titlu, IBAN, perioadă)
    iban_gasite: list = field(default_factory=list)
    format: str = ''


def normalizeaza(text) -> str:
    """Pentru comparări: fără diacritice, litere mici, doar litere/cifre separate prin spațiu."""
    t = unicodedata.normalize('NFKD', str(text or ''))
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()


def _celula(v):
    if v is None:
        return ''
    if isinstance(v, str):
        return v.strip()
    return v


def _decodeaza(continut: bytes) -> str:
    for cod in CODARI:
        try:
            return continut.decode(cod)
        except UnicodeDecodeError:
            continue
    raise EroareFisier('Nu am putut citi codarea fișierului.')


def _randuri_csv(continut: bytes) -> list:
    text = _decodeaza(continut)
    esantion = text[:8192]
    try:
        delim = csv.Sniffer().sniff(esantion, delimiters=';,\t|').delimiter
    except csv.Error:
        delim = max(';,\t|', key=esantion.count)
    return [[_celula(c) for c in r] for r in csv.reader(io.StringIO(text), delimiter=delim)]


def _randuri_xlsx(continut: bytes) -> list:
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(continut), read_only=True, data_only=True)
    except Exception as exc:
        raise EroareFisier(f'Fișier XLSX invalid: {exc}')
    ws = max(wb.worksheets, key=lambda s: s.max_row or 0)       # foaia cu cele mai multe rânduri
    return [[_celula(c) for c in r] for r in ws.iter_rows(values_only=True)]


def _e_antet(rand, cuvinte_cheie) -> bool:
    celule = [normalizeaza(c) for c in rand if isinstance(c, str) and c.strip()]
    if len(celule) < 3:
        return False
    return sum(1 for c in celule if any(k in c for k in cuvinte_cheie)) >= 2


def citeste(continut: bytes, nume: str) -> Tabel:
    from .mapare import CUVINTE_ANTET
    nume = (nume or '').lower()
    if nume.endswith('.xlsx') or nume.endswith('.xlsm'):
        brut, fmt = _randuri_xlsx(continut), 'xlsx'
    elif nume.endswith(('.csv', '.txt')):
        brut, fmt = _randuri_csv(continut), 'csv'
    elif nume.endswith('.xls'):
        raise EroareFisier('Formatul .xls vechi nu e acceptat: salvează fișierul ca .xlsx sau .csv.')
    else:
        raise EroareFisier('Format neacceptat. Încarcă un fișier .csv sau .xlsx.')
    brut = [r for r in brut if any(str(c).strip() for c in r)]
    if not brut:
        raise EroareFisier('Fișierul nu conține date.')

    idx = next((i for i, r in enumerate(brut[:40]) if _e_antet(r, CUVINTE_ANTET)), None)
    if idx is None:                                       # fallback: primul rând cu ≥3 celule text
        idx = next((i for i, r in enumerate(brut[:40]) if sum(1 for c in r if isinstance(c, str) and c) >= 3), 0)
    antet = [str(c).strip() or f'Coloana {j + 1}' for j, c in enumerate(brut[idx])]
    lungime = len(antet)
    randuri = [(r + [''] * lungime)[:lungime] for r in brut[idx + 1:]]
    inainte = brut[:idx]
    celule = [str(c) for r in inainte + brut[idx + 1: idx + 6] for c in r if c != '']
    iban = list(dict.fromkeys(i for c in celule for i in IBAN_RO.findall(c.replace(' ', '').upper())))
    return Tabel(antet=antet, randuri=randuri, randuri_inainte=inainte, iban_gasite=iban, format=fmt)
