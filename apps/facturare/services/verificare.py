"""Preluare date client din ANAF (RO, v9 public) și VIES (UE).

Model preluat din pkptooldjango `partners/services/anaf_vies.py`. Serviciile sunt
publice, fără autentificare. Funcțiile NU ridică excepții: întorc `Rezultat` cu
`ok=False` + `eroare`, ca indisponibilitatea ANAF/VIES să nu blocheze facturarea.

Ieșirea (`date`) e deja mapată pe câmpurile `Client`: denumire, cif, platitor_tva,
reg_com, adresa, oras, judet (cod ISO RO-xx), tara, plus `inactiv`, `ro_efactura`.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

import requests
from django.conf import settings

from apps.firme.models import JUDETE, normalize_cif

ANAF_URL = 'https://webservicesp.anaf.ro/api/PlatitorTvaRest/v9/tva'
VIES_URL = 'https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number'

EU_PREFIXE = frozenset({
    'AT', 'BE', 'BG', 'CY', 'CZ', 'DE', 'DK', 'EE', 'EL', 'ES', 'FI', 'FR', 'HR',
    'HU', 'IE', 'IT', 'LT', 'LU', 'LV', 'MT', 'NL', 'PL', 'PT', 'SE', 'SI', 'SK', 'XI',
})


@dataclass
class Rezultat:
    ok: bool = False
    gasit: bool = False
    eroare: str = ''
    date: dict = field(default_factory=dict)


def _timeout() -> int:
    return int(getattr(settings, 'EXTERNAL_VERIFY_TIMEOUT', 10))


def _s(v) -> str:
    return str(v).strip() if v is not None else ''


def _fara_diacritice(text: str) -> str:
    n = unicodedata.normalize('NFKD', text or '')
    return ''.join(c for c in n if not unicodedata.combining(c)).lower()


_JUDET_DUPA_NUME = {_fara_diacritice(nume): cod for cod, nume in JUDETE}


def cod_judet(nume_judet: str) -> str:
    """Nume județ ANAF (ex. „CLUJ", „MUNICIPIUL BUCUREŞTI") → cod ISO `RO-xx` sau ''."""
    n = _fara_diacritice(nume_judet)
    if 'bucure' in n:
        return 'RO-B'
    for nume, cod in _JUDET_DUPA_NUME.items():
        if nume in n:
            return cod
    return ''


def _localitate(loc: str, judet: str) -> str:
    """În București localitatea devine SECTORn (cerința CIUS-RO); altfel numele curat."""
    if 'bucure' in _fara_diacritice(judet):
        m = re.search(r'sector\w*\s*(\d)', _fara_diacritice(loc))
        if m:
            return f'SECTOR{m.group(1)}'
        return 'SECTOR1' if not loc else loc.strip()
    return re.sub(r'^(municipiul|oras(ul)?|comuna|com\.|mun\.|ors\.)\s+', '',
                  loc.strip(), flags=re.IGNORECASE)


def normalizeaza_tax_id(raw) -> tuple[str, str]:
    """(cod_țară, identificator). Fără prefix alfabetic → ('RO', cifre)."""
    t = re.sub(r'[^0-9A-Za-z]', '', str(raw or '')).upper()
    if len(t) > 2 and t[:2].isalpha():
        return t[:2], t[2:]
    return 'RO', normalize_cif(t)


def _adresa_anaf(sediu: dict, gen: dict) -> str:
    parti = [sediu.get('sdenumire_Strada'), sediu.get('snumar_Strada'),
             sediu.get('sdetalii_Adresa')]
    adr = ', '.join(_s(p) for p in parti if _s(p))
    return adr or _s(gen.get('adresa'))


def anaf(cui) -> Rezultat:
    """ANAF PlatitorTvaRest v9 pentru un CUI."""
    num = normalize_cif(cui)
    if not num:
        return Rezultat(eroare='CUI invalid')
    url = getattr(settings, 'ANAF_WS_URL', ANAF_URL)
    try:
        resp = requests.post(url, json=[{'cui': int(num), 'data': date.today().isoformat()}],
                             headers={'Content-Type': 'application/json'}, timeout=_timeout())
        resp.raise_for_status()
        body = resp.json()
    except (requests.RequestException, ValueError) as exc:
        return Rezultat(eroare=f'ANAF indisponibil: {exc}')

    found = body.get('found') or []
    if not found:
        cod = body.get('cod')
        if cod is not None and cod != 200:
            return Rezultat(eroare=f"ANAF: {body.get('message') or cod}")
        return Rezultat(ok=True, gasit=False, eroare='CUI inexistent în registrele ANAF')

    rec = found[0]
    gen = rec.get('date_generale') or {}
    tva = rec.get('inregistrare_scop_Tva') or {}
    inact = rec.get('stare_inactiv') or {}
    sediu = rec.get('adresa_sediu_social') or {}
    judet_nume = _s(sediu.get('sdenumire_Judet'))
    return Rezultat(ok=True, gasit=True, date={
        'denumire': _s(gen.get('denumire')),
        'cif': num,
        'platitor_tva': bool(tva.get('scpTVA')),
        'reg_com': _s(gen.get('nrRegCom')),
        'adresa': _adresa_anaf(sediu, gen),
        'oras': _localitate(_s(sediu.get('sdenumire_Localitate')), judet_nume),
        'judet': cod_judet(judet_nume),
        'tara': 'RO',
        'inactiv': bool(inact.get('statusInactivi')),
        'ro_efactura': bool(gen.get('statusRO_e_Factura')),
        'stare': _s(gen.get('stare_inregistrare')),
    })


def vies(cod_tara: str, numar: str) -> Rezultat:
    """VIES REST. `valid=false` = TVA invalid; indisponibil = eroare (nu blocăm)."""
    cc = (cod_tara or '').upper()
    vn = re.sub(r'[^0-9A-Za-z+*.]', '', str(numar or ''))
    if len(cc) != 2 or not vn:
        return Rezultat(eroare='Cod țară sau număr TVA invalid')
    try:
        resp = requests.post(getattr(settings, 'VIES_REST_URL', VIES_URL),
                             json={'countryCode': cc, 'vatNumber': vn}, timeout=_timeout())
        resp.raise_for_status()
        body = resp.json()
    except (requests.RequestException, ValueError) as exc:
        return Rezultat(eroare=f'VIES indisponibil: {exc}')
    if 'valid' not in body:
        err = body.get('userError') or (body.get('errorWrappers') or [{}])[0].get('error') \
            or 'răspuns VIES neașteptat'
        return Rezultat(eroare=f'VIES: {err}')
    valid = bool(body.get('valid'))
    adresa = _s(body.get('address') or body.get('traderAddress'))
    nume = _s(body.get('name') or body.get('traderName'))
    if nume == '---':
        nume = ''
    if adresa == '---':
        adresa = ''
    return Rezultat(ok=True, gasit=valid, eroare='' if valid else 'Cod TVA invalid în VIES', date={
        'denumire': nume,
        'cif': vn,
        'platitor_tva': valid,
        'adresa': ' '.join(adresa.split()),
        'oras': '',
        'judet': '',
        'tara': 'GR' if cc == 'EL' else cc,
    })


def cauta(tax_id) -> Rezultat:
    """Rutare: prefix UE (≠ RO) → VIES, altfel ANAF."""
    cc, numar = normalizeaza_tax_id(tax_id)
    if cc in EU_PREFIXE:
        return vies(cc, numar)
    return anaf(numar)
