"""Extragerea datelor dintr-un document extern (factură/bon/chitanță): număr, dată, sumă, monedă, CUI, IBAN.

Surse: PDF cu strat de text (pypdf) și XML UBL (e-Factura primită pe alte căi). Pozele și scanările fără text nu pot fi
citite aici: documentul se creează „incomplet" și datele se completează manual din formular. Extragerea e euristică:
rezultatul este o PROPUNERE care se verifică în ecranul documentului.
"""
from __future__ import annotations

import io
import re
import unicodedata
from decimal import Decimal

from apps.banca.services import mapare as mp

IBAN_RO = re.compile(r'RO\d{2}[A-Z]{4}[A-Z0-9]{16}')
_ETICHETE_FINALE = r'(?:total\s+de\s+plata|total\s+general|total\s+factura|total\s+cu\s+tva|valoare\s+totala|de\s+plata|suma\s+de\s+plata)'
_SUMA = r'([0-9][0-9.,\s]{0,14}[0-9])'
LIMITA_PAGINI = 6


_LITERA_IN_CIFRA = {'O': '0', 'I': '1', 'S': '5', 'B': '8', 'Z': '2'}
_CIFRA_IN_LITERA = {v: k for k, v in _LITERA_IN_CIFRA.items()}


def iban_valid(iban: str) -> bool:
    """Cifra de control IBAN (mod 97)."""
    if not re.fullmatch(r'[A-Z]{2}\d{2}[A-Z0-9]{11,30}', iban or ''):
        return False
    return int(''.join(str(int(c, 36)) for c in iban[4:] + iban[:4])) % 97 == 1


def repara_iban(iban: str, max_schimbari: int = 4) -> str:
    """Corectează confuziile tipice de OCR astfel încât IBAN-ul să treacă verificarea mod 97.

    Întâi litere citite în loc de cifre (O→0, I→1, S→5, B→8, Z→2), cu cât mai puține schimbări; apoi cel mult o cifră citită
    în loc de literă. Verificarea mod 97 acceptă din greșeală 1 din 97 de variante, de aceea căutarea e restrânsă și ordonată.
    Dacă nu există o corecție, întoarce IBAN-ul neschimbat."""
    if iban_valid(iban):
        return iban
    from itertools import combinations
    litere = [k for k, c in enumerate(iban) if k >= 8 and c in _LITERA_IN_CIFRA]
    for n in range(1, min(max_schimbari, len(litere)) + 1):
        for comb in combinations(litere, n):
            v = list(iban)
            for k in comb:
                v[k] = _LITERA_IN_CIFRA[v[k]]
            if iban_valid(''.join(v)):
                return ''.join(v)
    for k, c in enumerate(iban):
        if k >= 8 and c in _CIFRA_IN_LITERA:
            cand = iban[:k] + _CIFRA_IN_LITERA[c] + iban[k + 1:]
            if iban_valid(cand):
                return cand
    return iban


def _fara_diacritice(text: str) -> str:
    n = unicodedata.normalize('NFKD', text or '')
    return ''.join(c for c in n if not unicodedata.combining(c))


def text_din_pdf(continut: bytes) -> str:
    try:
        from pypdf import PdfReader
        cititor = PdfReader(io.BytesIO(continut))
        return '\n'.join((p.extract_text() or '') for p in cititor.pages[:LIMITA_PAGINI])
    except Exception:
        return ''


def date_din_xml(continut: bytes) -> dict:
    """Factură UBL (e-Factura): date exacte, fără euristici."""
    try:
        from apps.efactura.services import ubl_parser
        f = ubl_parser.parseaza_factura(continut)
        plata = ubl_parser.date_plata(continut)
    except Exception:
        return {}
    return {'numar': f.get('numar_factura', ''), 'data': f.get('data_emitere'), 'suma': f.get('valoare_totala'),
            'moneda': f.get('moneda') or 'RON', 'cui': f.get('furnizor_cif', ''), 'partener': f.get('furnizor_nume', ''),
            'iban': plata.get('iban', ''), 'text': ''}


def _suma_totala(t: str):
    """Totalul facturii: ultima etichetă „total de plată/general…", altfel cea mai mare sumă de după „total"."""
    finale = [mp.parse_suma(m.group(1)) for m in re.finditer(rf'{_ETICHETE_FINALE}\s*[:\-]?\s*(?:lei|ron|eur|usd)?\s*{_SUMA}', t)]
    finale = [x for x in finale if x and x > 0]
    if finale:
        return finale[-1]
    oricare = [mp.parse_suma(m.group(1)) for m in re.finditer(rf'\btotal\b\s*[:\-]?\s*(?:lei|ron|eur|usd)?\s*{_SUMA}', t)]
    oricare = [x for x in oricare if x and x > 0]
    return max(oricare) if oricare else None


def _data(t: str):
    pat = r'(\d{2}[./-]\d{2}[./-]20\d{2}|20\d{2}-\d{2}-\d{2})'
    for m in re.finditer(r'(?:data|date)[^0-9]{0,25}' + pat, t):
        d = mp.parse_data(m.group(1))
        if d:
            return d
    m = re.search(pat, t)
    return mp.parse_data(m.group(1)) if m else None


def _numar(t: str) -> str:
    m = re.search(r'serie\s*[:\-]?\s*([a-z]{1,8})\s*(?:nr\.?|numar)?\s*[:\-]?\s*(\d{1,10})', t)
    if m:
        return f'{m.group(1).upper()} {m.group(2)}'
    m = re.search(r'(?:factura|invoice|bon\s+fiscal|chitanta)\s*(?:fiscala)?\s*(?:nr\.?|no\.?|numar)\s*[:\-]?\s*'
                  r'([a-z0-9][a-z0-9/\-]*(?:\s[a-z0-9/\-]*\d[a-z0-9/\-]*)?)', t)
    return m.group(1).strip().upper() if m else ''


def extrage_din_text(text: str, cif_propriu: str = '', ibanuri_proprii: set | None = None) -> dict:
    t = _fara_diacritice(text).lower()
    cuiuri = [c for c in re.findall(r'(?:cui|cif|c\.i\.f\.?|cod\s+fiscal|vat\s*(?:id|no)?)\s*[:\-]?\s*(?:ro)?\s*(\d{2,10})', t)
              if c != (cif_propriu or '')]
    ibanuri = [repara_iban(i) for i in IBAN_RO.findall(re.sub(r'\s+', '', text).upper())]
    ibanuri = [i for i in ibanuri if i not in (ibanuri_proprii or set())]
    moneda = 'EUR' if re.search(r'\beur\b|€', t) and not re.search(r'\bron\b|\blei\b', t) else 'RON'
    tip = 'chitanta' if re.search(r'chitanta|bon\s+fiscal', t) else ('factura_primita' if 'factura' in t else 'alt')
    return {'numar': _numar(t), 'data': _data(t), 'suma': _suma_totala(t), 'moneda': moneda,
            'cui': cuiuri[0] if cuiuri else '', 'iban': ibanuri[0] if ibanuri else '', 'partener': '', 'tip': tip,
            'text': text[:4000]}


def extrage(continut: bytes, nume: str, cif_propriu: str = '', ibanuri_proprii: set | None = None, ocr: bool = True) -> dict:
    """Date din fișier. Chei: numar, data, suma, moneda, cui, iban, partener, tip, text, `ocr` (True dacă s-a folosit OCR).
    Imaginile și PDF-urile fără strat de text se citesc cu Tesseract (dacă `ocr` și e disponibil); altfel rezultatul e gol."""
    from . import ocr as modul_ocr
    n = (nume or '').lower()
    if n.endswith('.xml'):
        d = date_din_xml(continut)
        d.setdefault('tip', 'factura_primita')
        d['tip'] = 'factura_primita'
        return d
    if n.endswith('.pdf'):
        text = text_din_pdf(continut)
        if len(re.sub(r'\s', '', text)) >= 40:
            return extrage_din_text(text, cif_propriu, ibanuri_proprii)
        if ocr and modul_ocr.disponibil():                       # PDF scanat: fără strat de text
            text = modul_ocr.text_din_pdf_scanat(continut)
            return {**extrage_din_text(text, cif_propriu, ibanuri_proprii), 'ocr': True} if text.strip() else {'ocr': True, 'text': ''}
        return extrage_din_text(text, cif_propriu, ibanuri_proprii)
    if n.endswith(('.jpg', '.jpeg', '.png', '.webp')) and ocr and modul_ocr.disponibil():
        text = modul_ocr.text_din_imagine(continut)
        return {**extrage_din_text(text, cif_propriu, ibanuri_proprii), 'ocr': True} if text.strip() else {'ocr': True, 'text': ''}
    return {}


def partener_dupa_cui(cui: str) -> str:
    """Denumirea firmei din registrul ANAF (public). Gol la orice eroare."""
    if not cui:
        return ''
    try:
        from apps.facturare.services import verificare
        r = verificare.anaf(cui)
        return (r.date.get('denumire') or '') if r.ok and r.gasit else ''
    except Exception:
        return ''
