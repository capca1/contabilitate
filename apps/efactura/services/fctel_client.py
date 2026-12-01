"""Apeluri FCTEL (e-Factura): upload, stareMesaj, descărcare, listă mesaje.

Spec: pkptooldjango `docs/vfp/API_eFactura_Flux.md`. Upload și stareMesaj răspund
în XML (`<header ... />`), nu JSON. Fiecare apel e jurnalizat în `AnafCallLog`.
Limită globală api.anaf.ro: 1000 apeluri/minut.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

import requests
from django.conf import settings
from lxml import etree

from ..models import AnafCallLog

FCTEL_BASE = 'https://api.anaf.ro/{mediu}/FCTEL/rest'


def _base(token, mediu=None) -> str:
    """Mediul (test/prod) vine explicit de la apelant; implicit cel al aplicației OAuth.
    Token-ul OAuth este același pentru ambele medii."""
    return FCTEL_BASE.format(mediu=mediu or token.oauth_app.mediu)


def _log(token, endpoint, cif, status, ok, mesaj, t0):
    try:
        AnafCallLog.objects.create(
            token=token, endpoint=endpoint, cif=cif or '', http_status=status, ok=ok,
            mesaj=(mesaj or '')[:2000], durata_ms=int((time.monotonic() - t0) * 1000))
    except Exception:  # jurnalul nu trebuie să spargă apelul de business
        pass


def _headers(token, accept='*/*', **extra):
    return {'Authorization': f'Bearer {token.access_token}', 'Accept': accept, **extra}


def _parse_header(content: bytes):
    """Atributele elementului rădăcină `header` (fără namespace) sau {} la XML invalid."""
    try:
        root = etree.fromstring(content)
    except etree.XMLSyntaxError:
        return None, {}
    return root, {etree.QName(k).localname: v for k, v in root.attrib.items()}


@dataclass
class UploadResult:
    ok: bool = False
    id_incarcare: str = ''
    error: str = ''
    http_status: int | None = None


def upload(token, cif: str, xml: bytes, *, standard: str = 'UBL', b2c: bool = False,
           extern: bool = False, mediu=None) -> UploadResult:
    """POST upload/uploadb2c. `cif` = CUI-ul vânzătorului (drept SPV pentru token)."""
    endpoint = 'uploadb2c' if b2c else 'upload'
    params = {'standard': standard, 'cif': cif}
    if extern:
        params['extern'] = 'DA'
    t0 = time.monotonic()
    try:
        resp = requests.post(
            f'{_base(token, mediu)}/{endpoint}', params=params, data=xml,
            headers=_headers(token, **{'Content-Type': 'text/plain'}),
            timeout=settings.EXTERNAL_TIMEOUT)
    except requests.RequestException as exc:
        _log(token, f'FCTEL/{endpoint}', cif, None, False, str(exc), t0)
        return UploadResult(error=f'ANAF indisponibil: {exc}')

    res = UploadResult(http_status=resp.status_code)
    root, attrs = _parse_header(resp.content)
    if resp.status_code == 200 and attrs.get('index_incarcare') \
            and attrs.get('ExecutionStatus', '0') == '0':
        res.ok = True
        res.id_incarcare = attrs['index_incarcare']
        _log(token, f'FCTEL/{endpoint}', cif, 200, True, f'index_incarcare={res.id_incarcare}', t0)
        return res

    erori = []
    if root is not None:
        erori = [e.get('errorMessage', '') for e in root.iter() if e.get('errorMessage')]
    res.error = '; '.join(erori) or resp.text[:500] or f'HTTP {resp.status_code}'
    _log(token, f'FCTEL/{endpoint}', cif, resp.status_code, False, res.error, t0)
    return res


@dataclass
class StareResult:
    ok: bool = False            # apelul a reușit (nu înseamnă că factura e „ok")
    stare: str = ''             # ok | nok | in prelucrare | XML cu erori nepreluat de sistem
    id_descarcare: str = ''
    error: str = ''


def stare_mesaj(token, id_incarcare: str, mediu=None) -> StareResult:
    t0 = time.monotonic()
    try:
        resp = requests.get(
            f'{_base(token, mediu)}/stareMesaj', params={'id_incarcare': id_incarcare},
            headers=_headers(token), timeout=settings.EXTERNAL_TIMEOUT)
    except requests.RequestException as exc:
        _log(token, 'FCTEL/stareMesaj', '', None, False, str(exc), t0)
        return StareResult(error=f'ANAF indisponibil: {exc}')
    root, attrs = _parse_header(resp.content)
    if resp.status_code == 200 and attrs.get('stare'):
        _log(token, f'FCTEL/stareMesaj?id_incarcare={id_incarcare}', '', 200, True, attrs['stare'], t0)
        return StareResult(ok=True, stare=attrs['stare'], id_descarcare=attrs.get('id_descarcare', ''))
    erori = [e.get('errorMessage', '') for e in root.iter() if e.get('errorMessage')] if root is not None else []
    err = '; '.join(erori) or resp.text[:300] or f'HTTP {resp.status_code}'
    _log(token, 'FCTEL/stareMesaj', '', resp.status_code, False, err, t0)
    return StareResult(error=err)


def descarcare(token, id_descarcare: str, mediu=None) -> dict:
    """GET descarcare?id= → ZIP semnat MF. {ok, continut, error}."""
    t0 = time.monotonic()
    try:
        resp = requests.get(f'{_base(token, mediu)}/descarcare', params={'id': id_descarcare},
                            headers=_headers(token), timeout=settings.EXTERNAL_TIMEOUT * 2)
    except requests.RequestException as exc:
        _log(token, 'FCTEL/descarcare', '', None, False, str(exc), t0)
        return {'ok': False, 'continut': b'', 'error': f'ANAF indisponibil: {exc}'}
    if resp.status_code == 200 and resp.content[:2] == b'PK':
        _log(token, f'FCTEL/descarcare?id={id_descarcare}', '', 200, True, f'{len(resp.content)} bytes', t0)
        return {'ok': True, 'continut': resp.content, 'error': ''}
    try:
        err = resp.json().get('eroare') or resp.text[:300]
    except ValueError:
        err = resp.text[:300]
    _log(token, f'FCTEL/descarcare?id={id_descarcare}', '', resp.status_code, False, err, t0)
    return {'ok': False, 'continut': b'', 'error': err or f'HTTP {resp.status_code}'}


def _get_json(token, url, params, endpoint, cif):
    """GET JSON cu jurnalizare. Întoarce (status, data, eroare)."""
    t0 = time.monotonic()
    try:
        resp = requests.get(url, params=params, headers=_headers(token, accept='application/json'),
                            timeout=settings.EXTERNAL_TIMEOUT)
        data = resp.json()
    except requests.RequestException as exc:
        _log(token, endpoint, cif, None, False, str(exc), t0)
        return None, {}, f'ANAF indisponibil: {exc}'
    except ValueError:
        _log(token, endpoint, cif, resp.status_code, False, resp.text[:300], t0)
        return resp.status_code, {}, f'Răspuns ANAF neinterpretabil (HTTP {resp.status_code})'
    err = data.get('eroare', '') or ''
    if 'nu exista mesaje' in err.lower() or 'nu există mesaje' in err.lower():
        err = ''                       # rezultat gol normal, nu eroare
    ok = resp.status_code == 200 and not err
    _log(token, endpoint, cif, resp.status_code, ok,
         err or f"{len(data.get('mesaje') or [])} mesaje", t0)
    return resp.status_code, data, err or ('' if resp.status_code == 200 else f'HTTP {resp.status_code}')


def lista_mesaje(token, cif: str, zile: int = 60, filtru: str = '', mediu=None) -> dict:
    """GET listaMesajeFactura (filtru: P=primite, T=trimise, E=erori, R=mesaj cumpărător).

    `plafonat`=True când ANAF refuză pe motiv de volum (>~500) — apelantul trece pe paginat.
    """
    params = {'zile': max(1, min(60, int(zile))), 'cif': cif}
    if filtru:
        params['filtru'] = filtru
    status, data, err = _get_json(token, f'{_base(token, mediu)}/listaMesajeFactura', params,
                                  'FCTEL/listaMesajeFactura', cif)
    return {'ok': status == 200 and not err, 'status': status, 'mesaje': data.get('mesaje') or [],
            'error': err, 'plafonat': bool(err and re.search(r'mai mare dec[aă]t|500', err, re.I))}


def lista_mesaje_paginata(token, cif: str, start_ms: int, end_ms: int, pagina: int = 1,
                          filtru: str = '', mediu=None) -> dict:
    """GET listaMesajePaginatieFactura — o pagină (~500 mesaje); timpii în milisecunde."""
    params = {'startTime': int(start_ms), 'endTime': int(end_ms), 'cif': cif, 'pagina': int(pagina)}
    if filtru:
        params['filtru'] = filtru
    status, data, err = _get_json(token, f'{_base(token, mediu)}/listaMesajePaginatieFactura', params,
                                  f'FCTEL/listaMesajePaginatieFactura?pagina={pagina}', cif)
    return {'ok': status == 200 and not err, 'status': status, 'mesaje': data.get('mesaje') or [],
            'total_pagini': int(data.get('numar_total_pagini') or 0), 'error': err}


def lista_completa(token, cif: str, zile: int = 60, filtru: str = '', mediu=None, max_pagini: int = 20) -> dict:
    """Lista completă pe ultimele `zile`; trece automat pe varianta paginată peste plafon."""
    r = lista_mesaje(token, cif, zile, filtru, mediu)
    if r['ok'] or not r['plafonat']:
        return r
    from datetime import timedelta

    from django.utils import timezone
    end = timezone.now()
    start = end - timedelta(days=max(1, min(60, int(zile))))
    mesaje, pagina, total = [], 1, 1
    while True:
        p = lista_mesaje_paginata(token, cif, int(start.timestamp() * 1000), int(end.timestamp() * 1000),
                                  pagina, filtru, mediu)
        if not p['ok']:
            return {'ok': False, 'status': p['status'], 'mesaje': mesaje, 'error': p['error'], 'plafonat': False}
        mesaje += p['mesaje']
        total = max(1, p['total_pagini'])
        if pagina >= total or pagina >= max_pagini:
            break
        pagina += 1
    return {'ok': True, 'status': 200, 'mesaje': mesaje, 'error': '', 'plafonat': False}
