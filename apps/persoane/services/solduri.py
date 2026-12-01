"""Soldurile persoanei pe categorii, recunoașterea ei în extrase și alocarea tranzacțiilor pe categorii."""
from __future__ import annotations

import re
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.banca.models import TranzactieBancara
from apps.banca.services.citire import normalizeaza

from ..models import CATEGORII, MiscareSold, Persoana

TOL = Decimal('0.01')


# ── solduri ──────────────────────────────────────────────────────────────

def solduri(persoana: Persoana) -> dict:
    """{'categorii': [{cod, eticheta, cont, sold, intrari, iesiri}], 'total': Decimal}.
    sold > 0: firma datorează persoanei; sold < 0: persoana datorează firmei."""
    agg = {r['categorie']: r for r in persoana.miscari.values('categorie').annotate(
        s=Sum('suma'))}
    rez, total = [], Decimal('0')
    for cod, eticheta, cont, descriere in CATEGORII:
        sold = Decimal((agg.get(cod) or {}).get('s') or 0).quantize(TOL)
        mis = persoana.miscari.filter(categorie=cod)
        rez.append({'cod': cod, 'eticheta': eticheta, 'cont': cont, 'descriere': descriere, 'sold': sold,
                    'nr': mis.count(),
                    'crestere': Decimal(mis.filter(suma__gt=0).aggregate(s=Sum('suma'))['s'] or 0).quantize(TOL),
                    'scadere': Decimal(mis.filter(suma__lt=0).aggregate(s=Sum('suma'))['s'] or 0).quantize(TOL)})
        total += sold
    return {'categorii': rez, 'total': total}


def registru(persoana: Persoana, categorie: str = '') -> list[dict]:
    """Mișcările în ordine cronologică, cu soldul curent (pe categorie dacă e filtrat, altfel total)."""
    qs = persoana.miscari.select_related('tranzactie', 'tranzactie__cont')
    if categorie:
        qs = qs.filter(categorie=categorie)
    curent, out = Decimal('0'), []
    for m in qs.order_by('data', 'id'):
        curent += m.suma
        out.append({'m': m, 'sold': curent})
    return out


# ── recunoașterea persoanei în extrase ────────────────────────────────────

def persoana_pentru(t: TranzactieBancara, persoane=None):
    """Persoana al cărei nume/alias/IBAN apare pe tranzacție (prima potrivire), sau None."""
    persoane = persoane if persoane is not None else Persoana.objects.filter(firma=t.firma, activ=True)
    text = normalizeaza(f'{t.contrapartida} {t.descriere}')
    iban = (t.iban_contrapartida or '').upper()
    for p in persoane:
        if iban and iban in p.ibanuri():
            return p
        for nume in p.nume_potrivire():
            n = normalizeaza(nume)
            if n and re.search(rf'(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])', text):
                return p
    return None


def propune_categorie(t: TranzactieBancara) -> tuple[str, str]:
    """(categorie, motiv) — doar o propunere; utilizatorul confirmă sau schimbă."""
    text = normalizeaza(f'{t.descriere} {t.referinta}')
    intrare = t.suma > 0
    if 'salar' in text:
        return 'salariu', 'în descriere apare „salariu"'
    if 'dividend' in text:
        return 'dividende', 'în descriere apare „dividend"'
    if 'avans' in text:
        return 'avans_decontare', ('restituire avans' if intrare else 'avans acordat') + ' (cuvântul „avans")'
    if 'rest de plata' in text or 'decont' in text:
        return 'cheltuieli_personal', 'rest de plată / decont'
    if 'imprumut' in text or 'rambursare' in text:
        return 'imprumut_asociat', ('împrumut' if intrare else 'rambursare') + ' (cuvântul din descriere)'
    return 'imprumut_asociat', 'bani intrați de la persoană' if intrare else 'plată către persoană'


def propuneri(firma) -> list[dict]:
    """Tranzacții nealocate care par să privească o persoană: [{t, persoana, categorie, motiv}]."""
    persoane = list(Persoana.objects.filter(firma=firma, activ=True))
    if not persoane:
        return []
    out = []
    qs = (TranzactieBancara.objects.filter(firma=firma, stare__in=['nepotrivita'])
          .filter(miscari_sold__isnull=True).select_related('cont').order_by('-data', '-id'))
    for t in qs:
        p = persoana_pentru(t, persoane)
        if p:
            cat, motiv = propune_categorie(t)
            out.append({'t': t, 'persoana': p, 'categorie': cat, 'motiv': motiv})
    return out


# ── alocarea unei tranzacții pe categorii ─────────────────────────────────

@transaction.atomic
def aloca_tranzactie(t: TranzactieBancara, persoana: Persoana, alocari: list[tuple[str, Decimal]], user=None) -> None:
    """Alocă ÎNTREAGA tranzacție persoanei, împărțită pe categorii: [(categorie, sumă pozitivă)].

    Suma totală trebuie să fie egală cu valoarea tranzacției (între 2 categorii se poate împărți).
    Semnul mișcării = semnul tranzacției (încasare de la persoană = +, plată către persoană = −)."""
    valide = {c[0] for c in CATEGORII}
    if t.firma_id != persoana.firma_id:
        raise ValueError('Persoana nu aparține firmei tranzacției.')
    if t.miscari_sold.exists():
        raise ValueError('Tranzacția este deja alocată unei persoane.')
    if t.stare not in ('nepotrivita',):
        raise ValueError('Tranzacția are deja o altă stare; redeschide-o întâi.')
    total = Decimal('0')
    for cat, suma in alocari:
        if cat not in valide:
            raise ValueError('Categorie necunoscută.')
        if Decimal(suma) <= 0:
            raise ValueError('Sumele alocate trebuie să fie pozitive.')
        total += Decimal(suma)
    if abs(total - abs(t.suma)) > TOL:
        raise ValueError(f'Suma alocată ({total:.2f}) trebuie să fie egală cu tranzacția ({abs(t.suma):.2f}).')
    semn = 1 if t.suma > 0 else -1
    for cat, suma in alocari:
        MiscareSold.objects.create(
            firma=t.firma, persoana=persoana, data=t.data_contabila, categorie=cat, suma=semn * Decimal(suma).quantize(TOL),
            descriere=(t.referinta or t.descriere or t.contrapartida)[:255], tranzactie=t,
            creat_de=user if getattr(user, 'pk', None) else None)
    t.stare = 'asociat'
    t.nota = f'decontare cu {persoana.nume}'
    t.save(update_fields=['stare', 'nota'])


@transaction.atomic
def desface_tranzactie(t: TranzactieBancara) -> None:
    t.miscari_sold.all().delete()
    if t.stare == 'asociat':
        t.stare, t.nota = 'nepotrivita', ''
        t.save(update_fields=['stare', 'nota'])
