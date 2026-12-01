"""Potrivirea tranzacțiilor cu documente: propuneri cu scor, nu confirmări automate.

Plată (sumă negativă) → facturi primite din ANAF neplătite (+ documente încărcate cu sumă).
Încasare (sumă pozitivă) → facturi emise neîncasate (din aplicație sau din ANAF „trimise").
Indicii și punctaj: sumă exactă 50 · număr factură în text 40 · IBAN furnizor 40 · CUI contraparte 30 (în text: 20) ·
număr fără serie după „factura/fct" 30 · nume partener 15. O propunere apare de la scorul 60.
Dacă numărul facturii se potrivește dar suma diferă, propunerea apare cu mențiunea „sumă diferită".
"""
from __future__ import annotations

import re
from decimal import Decimal

from apps.dosar.models import DocumentContabil
from apps.efactura.models import DocumentSPV
from apps.facturare.models import Factura

import itertools
import uuid

from ..models import Potrivire, TranzactieBancara
from . import alocare
from .citire import normalizeaza

PRAG = 60
PRAG_SIGUR = 90
_STOP = {'srl', 'sa', 'sc', 's', 'c', 'pfa', 'ii', 'si', 'the', 'and', 'ltd', 'gmbh', 'romania', 'plata', 'factura',
         'fact', 'nr', 'fa', 'transfer', 'ordin', 'payment', 'to', 'from', 'de', 'pentru', 'cont', 'money', 'added',
         'incasare', 'avans'}


def _compact(text) -> str:
    return re.sub(r'[^a-z0-9]', '', normalizeaza(text))


def _tokeni(text) -> set[str]:
    return {t for t in normalizeaza(text).split() if len(t) >= 3 and t not in _STOP}


def _cifre_numar(numar: str) -> str:
    """'CAP0622' → '622'; 'DLEC 0152' → '152'; fără cifre → ''."""
    m = re.search(r'(\d+)\s*$', str(numar or '').strip())
    return str(int(m.group(1))) if m else ''


def _scor_comun(t: TranzactieBancara, numar: str, nume: str, iban: str, cif: str, suma_doc: Decimal | None):
    text = t.text_cautare
    compact = _compact(text)
    scor, motive = 0, []
    suma_exacta = suma_doc is not None and abs(suma_doc) == abs(t.suma)
    if suma_exacta:
        scor += 50
        motive.append('sumă exactă')
    n = _compact(numar)
    numar_gasit = False
    if len(n) >= 4 and n in compact:
        scor += 40
        numar_gasit = True
        motive.append(f'număr „{numar}" în descriere')
    else:
        cifre = _cifre_numar(numar)
        if len(cifre) >= 3 and re.search(rf'(?:fact\w*|fct|fc|cv)[^0-9]{{0,12}}0*{cifre}(?!\d)', normalizeaza(text)):
            scor += 30
            numar_gasit = True
            motive.append(f'număr {cifre} după „factura"')
    if iban and (iban.upper() == (t.iban_contrapartida or '').upper() or iban.upper() in text.replace(' ', '').upper()):
        scor += 40
        motive.append('IBAN furnizor')
    if cif and len(cif) >= 4:
        if (t.cui_contrapartida or '') == cif:
            scor += 30
            motive.append('CUI contraparte')
        elif re.search(rf'(?<!\d){re.escape(cif)}(?!\d)', text):
            scor += 20
            motive.append('CUI în descriere')
    comune = _tokeni(nume) & _tokeni(text)
    if comune:
        scor += 15
        motive.append('nume: ' + ', '.join(sorted(comune)[:3]))
    if numar_gasit and not suma_exacta and suma_doc is not None:
        motive.append(f'sumă diferită (document: {abs(suma_doc)})')
    return scor, motive


def _are_semnal(motive) -> bool:
    """Există un indiciu de identificare (număr, IBAN, CUI, nume), nu doar suma exactă / data."""
    return any(m not in ('sumă exactă', 'dată compatibilă') and not m.startswith('sumă diferită') for m in motive)


def _bonus_data(t, data_doc, scor, motive):
    """+10 când plata e la cel mult 5 zile înainte sau 60 după data documentului (bon plătit pe loc, factură cu scadență)."""
    if data_doc and -5 <= (t.data_contabila - data_doc).days <= 60 and _are_semnal(motive):
        return scor + 10, motive + ['dată compatibilă']
    return scor, motive


def candidati(t: TranzactieBancara) -> list[dict]:
    """Documente posibile pentru tranzacție, cel mai bun scor primul."""
    out = []
    if t.suma < 0:
        qs = DocumentSPV.objects.filter(firma=t.firma, tip__icontains='PRIMITA', stare='parsat', platita_la__isnull=True,
                                        moneda__in=['', t.moneda])
        for d in qs:
            rest = alocare.restant_document(d)
            if rest <= alocare.TOL:
                continue
            scor, mot = _scor_comun(t, d.numar_factura, d.furnizor_nume, d.iban_furnizor, d.furnizor_cif, rest)
            if scor >= PRAG:
                out.append({'tip': 'spv', 'obj': d, 'scor': scor, 'motiv': ', '.join(mot)})
        for d in DocumentContabil.objects.filter(firma=t.firma, suma__isnull=False, directie='primit', moneda=t.moneda).exclude(tip='extras'):
            rest = alocare.restant_document(d)
            if rest <= alocare.TOL:
                continue
            scor, mot = _scor_comun(t, d.numar, d.partener, '', d.cui_partener, rest)
            scor, mot = _bonus_data(t, d.data_document, scor, mot)
            if scor >= PRAG:
                out.append({'tip': 'contabil', 'obj': d, 'scor': scor, 'motiv': ', '.join(mot)})
    else:
        facturi = list(Factura.objects.filter(firma=t.firma, emisa=True, incasata_la__isnull=True, moneda=t.moneda)
                       .exclude(mediu_trimitere='test').select_related('client'))
        for f in facturi:
            rest = alocare.restant_document(f)
            if rest <= alocare.TOL:
                continue
            scor, mot = _scor_comun(t, f.numar_complet, f.client.denumire, '', f.client.cif, rest)
            if scor >= PRAG:
                out.append({'tip': 'factura', 'obj': f, 'scor': scor, 'motiv': ', '.join(mot)})
        emise_app = {f.numar_complet for f in Factura.objects.filter(firma=t.firma, emisa=True)}
        for d in DocumentSPV.objects.filter(firma=t.firma, tip__icontains='TRIMISA', stare='parsat', platita_la__isnull=True):
            if d.numar_factura in emise_app:
                continue                       # aceeași factură apare deja ca „factură emisă" din aplicație
            rest = alocare.restant_document(d)
            if rest <= alocare.TOL:
                continue
            scor, mot = _scor_comun(t, d.numar_factura, d.beneficiar_nume, '', d.beneficiar_cif, rest)
            if scor >= PRAG:
                out.append({'tip': 'spv', 'obj': d, 'scor': scor, 'motiv': ', '.join(mot)})
        for d in DocumentContabil.objects.filter(firma=t.firma, suma__isnull=False, directie='emis', moneda=t.moneda).exclude(tip='extras'):
            rest = alocare.restant_document(d)
            if rest <= alocare.TOL:
                continue
            scor, mot = _scor_comun(t, d.numar, d.partener, '', d.cui_partener, rest)
            scor, mot = _bonus_data(t, d.data_document, scor, mot)
            if scor >= PRAG:
                out.append({'tip': 'contabil', 'obj': d, 'scor': scor, 'motiv': ', '.join(mot)})
    out.sort(key=lambda c: -c['scor'])
    return out


def _creeaza(t, c, grup='', suma=None) -> Potrivire:
    campuri = {'spv': 'document_spv', 'factura': 'factura', 'contabil': 'document_contabil'}
    return Potrivire.objects.create(tranzactie=t, scor=c['scor'], motiv=c['motiv'][:255], suma=suma if suma is not None else abs(t.suma),
                                    grup=grup, **{campuri[c['tip']]: c['obj']})


def combinatii(t: TranzactieBancara, max_docs: int = 14, max_marime: int = 5) -> list[list[dict]]:
    """Combinații de documente ale aceluiași partener ale căror sume RESTANTE însumează exact tranzacția.

    Ex.: plata de 4.500 lei către un furnizor = factura de 4.000 + factura de 500. Se caută de la 2 documente în sus
    și se oprește la cea mai mică dimensiune la care există soluții.
    """
    tinta = abs(t.suma)
    pool = []
    for p in alocare.pool(t):
        o = p['obj']
        if p['tip'] == 'spv':
            nume = o.furnizor_nume if t.suma < 0 else o.beneficiar_nume
            iban, cif = (o.iban_furnizor, o.furnizor_cif) if t.suma < 0 else ('', o.beneficiar_cif)
        elif p['tip'] == 'factura':
            nume, iban, cif = o.client.denumire, '', o.client.cif
        else:
            nume, iban, cif = o.partener, '', ''
        scor, mot = _scor_comun(t, '', nume, iban, cif, None)
        if scor >= 15:
            pool.append({**p, 'scor': scor, 'motiv': ', '.join(mot)})
    pool.sort(key=lambda x: -x['scor'])
    pool = [p for p in pool if p['restant'] <= tinta + alocare.TOL][:max_docs]
    for k in range(2, min(max_marime, len(pool)) + 1):
        gasite = [list(c) for c in itertools.combinations(pool, k)
                  if abs(sum(p['restant'] for p in c) - tinta) <= alocare.TOL]
        if gasite:
            gasite.sort(key=lambda c: -sum(p['scor'] for p in c))
            return gasite[:3]
    return []


def propune(tranzactii) -> int:
    """Creează propuneri (neconfirmate) pentru tranzacțiile nepotrivite fără propunere. Returnează câte au primit.

    Dacă niciun document singur nu acoperă exact suma, se propune o combinație de documente (propuneri cu același `grup`)."""
    n = 0
    for t in tranzactii:
        if t.stare != 'nepotrivita' or t.potriviri.exists():
            continue
        cand = candidati(t)
        exact = [c for c in cand if 'sumă exactă' in c['motiv']]
        if exact:
            for c in exact[:3]:
                _creeaza(t, c)
            n += 1
            continue
        combos = combinatii(t)
        for combo in combos[:1]:
            grup = uuid.uuid4().hex
            for p in combo:
                _creeaza(t, {'tip': p['tip'], 'obj': p['obj'], 'scor': 95,
                             'motiv': f'combinație de {len(combo)} documente = suma exactă ({abs(t.suma)})'},
                         grup=grup, suma=p['restant'])
        for c in cand[:3]:
            _creeaza(t, c, suma=min(alocare.restant_document(c['obj']), abs(t.suma)))
        n += bool(combos or cand)
    return n


def confirma(p: Potrivire) -> None:
    """Confirmă propunerea: alocă suma pe document (sau pe toată combinația). Documentul devine plătit/încasat doar dacă e
    acoperit integral; altfel rămâne „parțial". Valorile deja alocate nu se depășesc."""
    t = p.tranzactie
    grup = [p] if not p.grup else list(t.potriviri.filter(confirmata=False, grup=p.grup))
    alocari = []
    liber = alocare.nealocat(t)
    for q in grup:
        doc = q.document
        tip = alocare.tip_obiect(doc)[0]
        suma = q.suma if (q.grup and q.suma) else min(alocare.restant_document(doc), liber)
        alocari.append((tip, doc.pk, suma))
        liber -= suma
    alocare.aloca(t, alocari, grup=p.grup, motiv=p.motiv or 'propunere confirmată')


def anuleaza(t: TranzactieBancara) -> None:
    """Desface potrivirea confirmată (documentele revin „neplătite") și redeschide tranzacția."""
    alocare.desface(t)


def confirma_sigure(firma) -> int:
    """Confirmă în bloc propunerile cu scor ≥ 90, doar unde e un candidat clar și suma coincide (inclusiv combinații)."""
    n = 0
    for t in TranzactieBancara.objects.filter(firma=firma, stare='nepotrivita'):
        props = list(t.potriviri.filter(confirmata=False))
        if not props:
            continue
        p = props[0]
        if p.grup:
            confirma(p)
            n += 1
            continue
        clar = len(props) == 1 or p.scor - props[1].scor >= 20
        if p.scor >= PRAG_SIGUR and clar and 'sumă diferită' not in p.motiv and 'sumă exactă' in p.motiv:
            confirma(p)
            n += 1
    return n


def tranzactii_pentru_document(doc, limita: int = 5) -> list[dict]:
    """Potrivirea inversă: plăți (sau încasări, pentru documente emise) care pot corespunde unui document extern.

    Un document cu sumă acoperă o tranzacție nealocată cu suma egală cu restantul său sau cu un indiciu clar (număr, IBAN,
    CUI, nume). Documentele fără sumă nu se potrivesc automat (se completează întâi)."""
    if doc.suma is None:
        return []
    rest = alocare.restant_document(doc)
    if rest <= alocare.TOL:
        return []
    sens_negativ = doc.directie == 'primit'
    qs = TranzactieBancara.objects.filter(firma=doc.firma, stare__in=['nepotrivita', 'partiala'], moneda=doc.moneda)
    qs = qs.filter(suma__lt=0) if sens_negativ else qs.filter(suma__gt=0)
    out = []
    for t in qs.select_related('cont'):
        liber = alocare.nealocat(t)
        if liber <= alocare.TOL:
            continue
        scor, mot = _scor_comun(t, doc.numar, doc.partener, '', doc.cui_partener, rest if abs(liber - rest) <= alocare.TOL else None)
        scor, mot = _bonus_data(t, doc.data_document, scor, mot)
        if scor >= PRAG and _are_semnal(mot):
            out.append({'t': t, 'scor': scor, 'motiv': ', '.join(mot), 'liber': liber})
    out.sort(key=lambda x: -x['scor'])
    return out[:limita]
