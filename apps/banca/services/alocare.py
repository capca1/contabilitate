"""Alocarea sumelor: o tranzacție poate acoperi mai multe documente, iar un document poate fi plătit/încasat în părți.

Fiecare `Potrivire` confirmată are o `suma` alocată. Un document e „plătit/încasat" (`platita_la` / `incasata_la`) doar când
suma alocată acoperă totalul; până atunci e „parțial". O tranzacție e „potrivită" când e alocată integral, „parțială" când
mai are o sumă nealocată. Toleranța de rotunjire este de 0,01.
"""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.dosar.models import DocumentContabil
from apps.efactura.models import DocumentSPV
from apps.facturare.models import Factura

from ..models import Potrivire, TranzactieBancara

TOL = Decimal('0.01')
_FK = {DocumentSPV: ('spv', 'document_spv'), Factura: ('factura', 'factura'), DocumentContabil: ('contabil', 'document_contabil')}
_MODEL = {'spv': DocumentSPV, 'factura': Factura, 'contabil': DocumentContabil}


def tip_obiect(obj) -> tuple[str, str]:
    """(cod tip, nume câmp FK în Potrivire)."""
    return _FK[type(obj)]


def total_document(obj) -> Decimal:
    if isinstance(obj, DocumentSPV):
        return abs(obj.valoare_totala or Decimal('0'))
    if isinstance(obj, Factura):
        return abs(obj.total or Decimal('0'))
    return abs(obj.suma or Decimal('0'))


def platit_document(obj) -> Decimal:
    fk = tip_obiect(obj)[1]
    return Potrivire.objects.filter(**{fk: obj}, confirmata=True).aggregate(s=Sum('suma'))['s'] or Decimal('0')


def restant_document(obj) -> Decimal:
    return max(total_document(obj) - platit_document(obj), Decimal('0'))


def alocat_tranzactie(t: TranzactieBancara) -> Decimal:
    return t.potriviri.filter(confirmata=True).aggregate(s=Sum('suma'))['s'] or Decimal('0')


def nealocat(t: TranzactieBancara) -> Decimal:
    return max(abs(t.suma) - alocat_tranzactie(t), Decimal('0'))


def eticheta_doc(obj) -> str:
    if isinstance(obj, DocumentSPV):
        if obj.tip and 'TRIMISA' in obj.tip.upper():
            return f'Factură emisă {obj.numar_factura or obj.id_anaf} · {obj.beneficiar_nume or obj.cif_beneficiar}'
        return f'Factură primită {obj.numar_factura or obj.id_anaf} · {obj.furnizor_nume or obj.cif_emitent}'
    if isinstance(obj, Factura):
        return f'Factură emisă {obj.numar_complet} · {obj.client.denumire}'
    nr = f' {obj.numar}' if getattr(obj, 'numar', '') else ''
    return f'{obj.get_tip_display()}{nr} · {obj.partener or obj}'


def _data_document(obj):
    return getattr(obj, 'data_emitere', None) or getattr(obj, 'data_document', None)


def recalculeaza_document(obj) -> None:
    """Pune/scoate data de plată după suma alocată (complet plătit ⇒ data ultimei alocări)."""
    total = total_document(obj)
    fk = tip_obiect(obj)[1]
    conf = Potrivire.objects.filter(**{fk: obj}, confirmata=True).select_related('tranzactie')
    platit = sum((p.suma or Decimal('0')) for p in conf)
    complet = total > 0 and platit >= total - TOL
    data = max((p.tranzactie.data_contabila for p in conf), default=None) if complet else None
    camp = 'incasata_la' if isinstance(obj, Factura) else 'platita_la'
    if hasattr(obj, camp) and getattr(obj, camp) != data:
        setattr(obj, camp, data)
        obj.save(update_fields=[camp, 'actualizat_la'])


def recalculeaza_tranzactie(t: TranzactieBancara) -> None:
    are = t.potriviri.filter(confirmata=True).exists()
    if not are:
        if t.stare in ('potrivita', 'partiala'):
            t.stare = 'nepotrivita'
    else:
        t.stare = 'potrivita' if nealocat(t) <= TOL else 'partiala'
    t.save(update_fields=['stare'])


def pool(t: TranzactieBancara) -> list[dict]:
    """Documentele la care se poate aloca tranzacția (neplătite sau parțial plătite), cu totalul și restantul."""
    obiecte = []
    if t.suma < 0:
        obiecte += list(DocumentSPV.objects.filter(firma=t.firma, tip__icontains='PRIMITA', stare='parsat',
                                                   platita_la__isnull=True, moneda__in=['', t.moneda]).order_by('data_emitere'))
        obiecte += list(DocumentContabil.objects.filter(firma=t.firma, suma__isnull=False, directie='primit',
                                                        moneda=t.moneda).exclude(tip='extras').order_by('data_document'))
    else:
        facturi = list(Factura.objects.filter(firma=t.firma, emisa=True, incasata_la__isnull=True, moneda=t.moneda)
                       .exclude(mediu_trimitere='test').select_related('client').order_by('data_emitere'))
        numere = {f.numar_complet for f in Factura.objects.filter(firma=t.firma, emisa=True)}
        obiecte += facturi
        obiecte += [d for d in DocumentSPV.objects.filter(firma=t.firma, tip__icontains='TRIMISA', stare='parsat',
                                                          platita_la__isnull=True, moneda__in=['', t.moneda]).order_by('data_emitere')
                    if d.numar_factura not in numere]
        obiecte += list(DocumentContabil.objects.filter(firma=t.firma, suma__isnull=False, directie='emis',
                                                        moneda=t.moneda).exclude(tip='extras').order_by('data_document'))
    out = []
    for o in obiecte:
        total, platit = total_document(o), platit_document(o)
        restant = total - platit
        if restant > TOL:
            tip = tip_obiect(o)[0]
            out.append({'tip': tip, 'obj': o, 'id': f'{tip}:{o.pk}', 'eticheta': eticheta_doc(o), 'total': total,
                        'platit': platit, 'restant': restant, 'data': _data_document(o)})
    return out


@transaction.atomic
def aloca(t: TranzactieBancara, alocari: list[tuple[str, int, Decimal]], grup: str = '', motiv: str = 'alocare manuală') -> None:
    """Alocă sume pe documente: [(tip, id, sumă)]. Validează și ridică ValueError cu un mesaj clar."""
    if not alocari:
        raise ValueError('Alege cel puțin un document.')
    liber = nealocat(t)
    total = Decimal('0')
    de_creat = []
    vazute = set()
    for tip, oid, suma in alocari:
        if tip not in _MODEL:
            raise ValueError('Tip de document necunoscut.')
        obj = _MODEL[tip].objects.filter(pk=oid, firma=t.firma).first()
        if obj is None:
            raise ValueError('Document inexistent.')
        if (tip, oid) in vazute:
            raise ValueError('Același document apare de două ori.')
        vazute.add((tip, oid))
        suma = Decimal(suma).quantize(Decimal('0.01'))
        if suma <= 0:
            raise ValueError(f'Suma pentru „{eticheta_doc(obj)}" trebuie să fie pozitivă.')
        restant = restant_document(obj)
        if suma > restant + TOL:
            raise ValueError(f'„{eticheta_doc(obj)}" are de plătit doar {restant:.2f}; ai alocat {suma:.2f}.')
        total += suma
        de_creat.append((obj, suma))
    if total > liber + TOL:
        raise ValueError(f'Ai alocat {total:.2f}, dar din tranzacție au rămas doar {liber:.2f} nealocați.')
    t.potriviri.filter(confirmata=False).delete()
    for obj, suma in de_creat:
        fk = tip_obiect(obj)[1]
        Potrivire.objects.create(tranzactie=t, scor=100, motiv=motiv, suma=suma, confirmata=True, grup=grup, **{fk: obj})
    for obj, _ in de_creat:
        recalculeaza_document(obj)
    recalculeaza_tranzactie(t)


@transaction.atomic
def desface(t: TranzactieBancara) -> None:
    """Desface toate alocările tranzacției (documentele revin neplătite sau parțial plătite)."""
    docs = [p.document for p in t.potriviri.filter(confirmata=True) if p.document]
    t.potriviri.all().delete()
    for d in docs:
        recalculeaza_document(d)
    t.stare = 'nepotrivita'
    t.save(update_fields=['stare'])


@transaction.atomic
def desface_alocare(p: Potrivire) -> None:
    """Desface o singură alocare (restul rămân)."""
    t, doc = p.tranzactie, p.document
    p.delete()
    if doc is not None:
        recalculeaza_document(doc)
    recalculeaza_tranzactie(t)
