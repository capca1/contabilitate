"""Crearea unui document extern dintr-un fișier încărcat (cu extragere de date, deduplicare și completări)."""
from __future__ import annotations

import datetime as dt
import hashlib
from decimal import Decimal

from django.core.files.base import ContentFile

from apps.banca.models import ContBancar

from ..models import DocumentContabil
from . import extragere

EXTENSII = ('.pdf', '.jpg', '.jpeg', '.png', '.xml', '.webp', '.heic')
LIMITA_MB = 15


class EroareDocument(ValueError):
    pass


def nume_arhiva(doc) -> str:
    """Nume unic și descriptiv pentru fișier în pachet: data_partener_număr_id.ext."""
    import os
    import re
    ext = os.path.splitext(doc.nume_original or doc.fisier.name)[1].lower()[:6] or ''
    def sl(t, m):
        return re.sub(r'[^\w.-]+', '_', str(t or ''), flags=re.UNICODE).strip('_')[:m]
    parti = [doc.data_document.isoformat() if doc.data_document else f'{doc.luna:%Y-%m}', sl(doc.partener, 30), sl(doc.numar, 20), f'id{doc.pk}']
    return '_'.join(p for p in parti if p) + ext


def hash_fisier(continut: bytes) -> str:
    return hashlib.sha256(continut).hexdigest()


def creeaza(firma, nume: str, continut: bytes, user=None, directie: str = 'primit', sursa: str = 'incarcare',
            predefinite: dict | None = None, cauta_partener: bool = True, ocr: bool = True,
            amana: bool = False) -> DocumentContabil:
    """Salvează documentul și completează ce se poate din fișier. `predefinite` (ex. sumă/partener din tranzacție)
    se folosesc doar pentru câmpurile pe care extragerea nu le-a găsit. Ridică EroareDocument la fișier invalid/duplicat."""
    n = (nume or '').lower()
    if not n.endswith(EXTENSII):
        raise EroareDocument(f'„{nume}": format neacceptat (se acceptă PDF, imagini JPG/PNG și XML).')
    if len(continut) > LIMITA_MB * 1024 * 1024:
        raise EroareDocument(f'„{nume}": fișierul depășește {LIMITA_MB} MB.')
    if not continut:
        raise EroareDocument(f'„{nume}": fișier gol.')
    h = hash_fisier(continut)
    existent = DocumentContabil.objects.filter(firma=firma, hash_fisier=h).first()
    if existent:
        raise EroareDocument(f'„{nume}": a fost deja încărcat ({existent.partener or existent.numar or "fără nume"}).')

    if amana:                                   # salvare instantanee; citirea (OCR, ANAF) se face în fundal
        pre = predefinite or {}
        doc = DocumentContabil(firma=firma, tip=pre.get('tip') or 'alt', nume_original=nume[:255], partener=(pre.get('partener') or '')[:255],
                               suma=pre.get('suma'), data_document=pre.get('data'), moneda=pre.get('moneda') or 'RON', directie=directie,
                               sursa=sursa, hash_fisier=h, procesare='coada',
                               incarcat_de=user if getattr(user, 'pk', None) else None)
        doc.luna = (doc.data_document or dt.date.today()).replace(day=1)
        doc.fisier.save(nume[:120], ContentFile(continut), save=False)
        doc.save()
        return doc
    ibanuri = set(ContBancar.objects.filter(firma=firma).values_list('iban', flat=True))
    d = extragere.extrage(continut, nume, firma.cif, ibanuri, ocr=ocr)
    pre = predefinite or {}
    partener = d.get('partener') or ''
    if not partener and d.get('cui') and cauta_partener:
        partener = extragere.partener_dupa_cui(d['cui'])
    suma = d.get('suma')
    data = d.get('data')
    doc = DocumentContabil(
        firma=firma, tip=d.get('tip') or pre.get('tip') or 'alt', nume_original=nume[:255], numar=(d.get('numar') or '')[:60],
        partener=(partener or pre.get('partener') or '')[:255], cui_partener=(d.get('cui') or '')[:12],
        suma=suma if suma is not None else pre.get('suma'), data_document=data or pre.get('data'),
        moneda=d.get('moneda') or pre.get('moneda') or 'RON', directie=directie, sursa=sursa, hash_fisier=h,
        citit_ocr=bool(d.get('ocr')), text_ocr=(d.get('text') or '')[:8000] if d.get('ocr') else '',
        incarcat_de=user if getattr(user, 'pk', None) else None)
    doc.luna = (doc.data_document or dt.date.today()).replace(day=1)
    doc.fisier.save(nume[:120], ContentFile(continut), save=False)
    doc.save()
    return doc


def actualizeaza_luna(doc: DocumentContabil) -> None:
    doc.luna = (doc.data_document or dt.date.today()).replace(day=1)


def citeste_ocr(doc: DocumentContabil) -> bool:
    """(Re)citește documentul cu OCR și completează DOAR câmpurile încă goale (nu suprascrie ce a introdus utilizatorul).
    Întoarce True dacă s-a găsit text."""
    from . import ocr as modul_ocr
    if not modul_ocr.disponibil():
        return False
    with doc.fisier.open('rb') as fh:
        continut = fh.read()
    ibanuri = set(ContBancar.objects.filter(firma=doc.firma).values_list('iban', flat=True))
    d = extragere.extrage(continut, doc.nume_original or doc.fisier.name, doc.firma.cif, ibanuri, ocr=True)
    if not d or not (d.get('text') or '').strip():
        return False
    doc.citit_ocr, doc.text_ocr = True, d['text'][:8000]
    for camp, cheie in (('numar', 'numar'), ('cui_partener', 'cui'), ('suma', 'suma'), ('data_document', 'data')):
        if not getattr(doc, camp) and d.get(cheie):
            setattr(doc, camp, d[cheie])
    if not doc.partener and d.get('cui'):
        doc.partener = extragere.partener_dupa_cui(d['cui'])
    if doc.tip == 'alt' and d.get('tip'):
        doc.tip = d['tip']
    actualizeaza_luna(doc)
    doc.save()
    return True


def completeaza(doc: DocumentContabil, cauta_partener: bool = True) -> bool:
    """Citește documentul (text/XML/OCR) și completează câmpurile încă goale. Rularea se face în fundal, nu într-o cerere web.
    Întoarce True dacă s-a găsit ceva de completat."""
    with doc.fisier.open('rb') as fh:
        continut = fh.read()
    ibanuri = set(ContBancar.objects.filter(firma=doc.firma).values_list('iban', flat=True))
    d = extragere.extrage(continut, doc.nume_original or doc.fisier.name, doc.firma.cif, ibanuri, ocr=True)
    if d.get('ocr'):
        doc.citit_ocr, doc.text_ocr = True, (d.get('text') or '')[:8000]
    gasit = False
    for camp, cheie in (('numar', 'numar'), ('cui_partener', 'cui'), ('suma', 'suma'), ('data_document', 'data'), ('partener', 'partener')):
        val = d.get(cheie)
        if val and not getattr(doc, camp):
            setattr(doc, camp, val)
            gasit = True
    if not doc.partener and doc.cui_partener and cauta_partener:
        doc.partener = extragere.partener_dupa_cui(doc.cui_partener)
    if d.get('moneda') and doc.suma is not None and doc.moneda == 'RON' and d['moneda'] != 'RON':
        doc.moneda = d['moneda']
    if doc.tip == 'alt' and d.get('tip'):
        doc.tip = d['tip']
    actualizeaza_luna(doc)
    doc.save()
    return gasit


def proceseaza_urmatorul() -> bool:
    """Ia următorul document din coadă și îl citește. Întoarce False dacă nu mai e nimic de făcut."""
    doc = DocumentContabil.objects.filter(procesare='coada').order_by('id').first()
    if doc is None:
        return False
    # revendicare atomică: doar un proces îl poate lua
    if not DocumentContabil.objects.filter(pk=doc.pk, procesare='coada').update(procesare='in_curs'):
        return True
    doc.refresh_from_db()
    try:
        completeaza(doc)
        stare, eroare = 'gata', ''
    except Exception as exc:                                     # un fișier problematic nu blochează coada
        import logging
        logging.getLogger(__name__).exception('Procesare document %s', doc.pk)
        stare, eroare = 'eroare', f'{type(exc).__name__}: {exc}'[:255]
    DocumentContabil.objects.filter(pk=doc.pk).update(procesare=stare, eroare_procesare=eroare)
    return True


def proceseaza_coada(limita: int | None = None) -> int:
    """Procesează coada (sincron). Folosit de fundal, de comanda de management și de teste."""
    n = 0
    while (limita is None or n < limita) and proceseaza_urmatorul():
        n += 1
    return n


def pune_in_coada(documente) -> int:
    return DocumentContabil.objects.filter(pk__in=[d.pk for d in documente]).update(procesare='coada', eroare_procesare='')
