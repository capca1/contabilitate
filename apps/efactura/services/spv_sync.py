"""Sincronizare SPV → `DocumentSPV`: lista de mesaje, descărcarea ZIP-ului semnat MF, parsare UBL.

Facturile primite/trimise sunt REALE → sincronizarea folosește mereu mediul `prod`
(în `test` nu există facturi reale), indiferent de mediul de emitere al firmei.
ANAF păstrează mesajele doar 60 de zile — sincronizarea periodică e singura arhivă.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

import requests
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.firme.models import normalize_cif

from ..models import DocumentSPV
from . import fctel_client, token_vault, ubl_parser

logger = logging.getLogger(__name__)
MEDIU_SPV = 'prod'
TRANSFORMARE_URL = 'https://webservicesp.anaf.ro/prod/FCTEL/rest/transformare/{standard}/DA'
_RE_EMITENT = re.compile(r'cif_emitent\s*=?\s*(\d+)', re.I)
_RE_BENEFICIAR = re.compile(r'cif_beneficiar\s*=?\s*(\d+)', re.I)


def _data_creare(raw):
    s = str(raw or '').strip()
    fmt = {12: '%Y%m%d%H%M', 14: '%Y%m%d%H%M%S'}.get(len(s))
    if not fmt:
        return None
    try:
        return timezone.make_aware(datetime.strptime(s, fmt))
    except ValueError:
        return None


def _cif(m, camp, regex):
    v = normalize_cif(m.get(camp))
    if not v:
        g = regex.search(str(m.get('detalii') or ''))
        v = g.group(1) if g else ''
    return v[:20]


def sincronizeaza(firma, zile: int = 60, filtre=('P', 'T')) -> dict:
    """Aduce lista (primite + trimise) și o upsert-ează. {ok, noi, existente, error}."""
    token = token_vault.get_valid_token(firma)
    if token is None:
        return {'ok': False, 'noi': 0, 'existente': 0,
                'error': 'Token ANAF indisponibil — reautorizează firma.'}
    noi = existente = 0
    for filtru in filtre:
        r = fctel_client.lista_completa(token, firma.cif, zile=zile, filtru=filtru, mediu=MEDIU_SPV)
        if not r['ok']:
            return {'ok': False, 'noi': noi, 'existente': existente,
                    'error': r['error'] or f"HTTP {r['status']}"}
        mesaje = [m for m in r['mesaje'] if str(m.get('id') or '').strip()]
        ids = {str(m['id']).strip() for m in mesaje}
        deja = set(DocumentSPV.objects.filter(id_anaf__in=ids).values_list('id_anaf', flat=True))
        de_creat, vazute = [], set()
        for m in mesaje:
            id_anaf = str(m['id']).strip()
            if id_anaf in deja or id_anaf in vazute:
                continue
            vazute.add(id_anaf)
            de_creat.append(DocumentSPV(
                firma=firma, id_anaf=id_anaf, id_solicitare=str(m.get('id_solicitare') or '')[:32],
                tip=str(m.get('tip') or '')[:40], data_creare=_data_creare(m.get('data_creare')),
                detalii=str(m.get('detalii') or ''), cif_emitent=_cif(m, 'cif_emitent', _RE_EMITENT),
                cif_beneficiar=_cif(m, 'cif_beneficiar', _RE_BENEFICIAR)))
        DocumentSPV.objects.bulk_create(de_creat, batch_size=500, ignore_conflicts=True)
        noi += len(de_creat)
        existente += len(ids) - len(de_creat)
    return {'ok': True, 'noi': noi, 'existente': existente, 'error': ''}


def aplica_plata(doc: DocumentSPV, xml: bytes) -> None:
    """Copiază în document datele de plată din XML (IBAN, titular, referință, mod)."""
    p = ubl_parser.date_plata(xml)
    doc.iban_furnizor = (p.get('iban') or '')[:34]
    doc.titular_cont = (p.get('titular') or '')[:255]
    doc.referinta_plata = (p.get('referinta') or '')[:140]
    doc.mod_plata = (p.get('mod') or '')[:60]


def descarca_document(token, doc: DocumentSPV) -> bool:
    """Descarcă ZIP-ul, îl arhivează și parsează factura. Salvează rândul."""
    r = fctel_client.descarcare(token, doc.id_anaf, mediu=MEDIU_SPV)
    if not r['ok']:
        doc.stare, doc.eroare = 'eroare', r['error'][:1000]
        doc.save(update_fields=['stare', 'eroare', 'actualizat_la'])
        return False
    doc.zip_arhiva.save(f'{doc.id_anaf}.zip', ContentFile(r['continut']), save=False)
    doc.descarcat_la = timezone.now()
    doc.eroare = ''
    try:
        xml = ubl_parser.extrage_xml_din_zip(r['continut'])
        if xml and doc.e_factura:
            camp = ubl_parser.parseaza_factura(xml)
            camp.pop('e_credit_note', None)
            for k, v in camp.items():
                setattr(doc, k, v)
            aplica_plata(doc, xml)
        doc.stare = 'parsat'
    except Exception as exc:                       # arhiva rămâne, marcăm eroarea
        logger.warning('SPV %s: parsare eșuată — %s', doc.id_anaf, exc)
        doc.stare, doc.eroare = 'eroare', f'Parsare: {exc}'[:1000]
    doc.save()
    return doc.stare == 'parsat'


def descarca_urmatoarele(firma, limit: int = 30) -> dict:
    """Descarcă până la `limit` documente nedescărcate (cele mai noi întâi)."""
    ramase = DocumentSPV.objects.filter(firma=firma, stare='nou')
    token = token_vault.get_valid_token(firma)
    if token is None:
        return {'ok': 0, 'esec': 0, 'ramase': ramase.count(), 'error': 'Token ANAF indisponibil.'}
    ok = esec = 0
    for doc in ramase.order_by('-data_creare')[:limit]:
        if descarca_document(token, doc):
            ok += 1
        else:
            esec += 1
    return {'ok': ok, 'esec': esec, 'error': '',
            'ramase': DocumentSPV.objects.filter(firma=firma, stare='nou').count()}


def pdf_pentru(doc: DocumentSPV) -> bytes:
    """PDF-ul unei facturi din SPV (serviciul public ANAF XmlToPdf), cu cache pe disc."""
    if doc.pdf_fisier:
        try:
            return doc.pdf_fisier.open('rb').read()
        except FileNotFoundError:
            pass
    if not doc.zip_arhiva:
        return b''
    xml = ubl_parser.extrage_xml_din_zip(doc.zip_arhiva.open('rb').read())
    if not xml:
        return b''
    try:
        resp = requests.post(TRANSFORMARE_URL.format(standard=ubl_parser.tip_transformare(xml)), data=xml,
                             headers={'Content-Type': 'text/plain'}, timeout=60)
    except requests.RequestException as exc:
        doc.eroare = f'PDF: ANAF indisponibil — {exc}'[:1000]
        doc.save(update_fields=['eroare', 'actualizat_la'])
        return b''
    if resp.status_code == 200 and resp.content[:4] == b'%PDF':
        doc.pdf_fisier.save(f'{doc.id_anaf}.pdf', ContentFile(resp.content), save=True)
        return resp.content
    doc.eroare = f'PDF: HTTP {resp.status_code} — {resp.text[:200]}'[:1000]
    doc.save(update_fields=['eroare', 'actualizat_la'])
    return b''
