"""Soldurile persoanei structurate pe roluri și conturi, recunoașterea în extrase și alocarea tranzacțiilor."""
from __future__ import annotations

import re
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.banca.models import TranzactieBancara
from apps.banca.services.citire import normalizeaza

from ..models import (
    CATEGORII_BY_CODE,
    CATEGORII_META,
    ROLURI_DICT,
    MiscareSold,
    Persoana,
)

TOL = Decimal('0.01')


# ── solduri pe categorii și roluri ─────────────────────────────────────────

def _categorie_stats(persoana: Persoana, meta: dict, agg_map: dict) -> dict:
    cod = meta['cod']
    mis = persoana.miscari.filter(categorie=cod)
    sold = Decimal((agg_map.get(cod) or {}).get('s') or 0).quantize(TOL)
    crestere = Decimal(mis.filter(suma__gt=0).aggregate(s=Sum('suma'))['s'] or 0).quantize(TOL)
    scadere = Decimal(mis.filter(suma__lt=0).aggregate(s=Sum('suma'))['s'] or 0).quantize(TOL)
    if sold > 0:
        directie_label = 'firma datorează persoanei'
    elif sold < 0:
        directie_label = 'de justificat / recuperat' if meta['natura'] == 'activ' else 'plătit în avans / de recuperat'
    else:
        directie_label = 'echilibrat'
    return {
        'cod': cod,
        'eticheta': meta['eticheta'],
        'cont': meta['cont_titlu'],
        'cont_cod': meta['cont'],
        'rol': meta['rol'],
        'natura': meta['natura'],
        'descriere': meta['descriere'],
        'sold': sold,
        'nr': mis.count(),
        'crestere': crestere,
        'scadere': scadere,
        'directie_label': directie_label,
    }


def solduri(persoana: Persoana) -> dict:
    """Returnează soldurile pe categorii permise (+ cele cu mișcări istorice) și totaluri necompensate.

    Notă: `total_datorie_firma` și `total_de_recuperat` NU compensează roluri sau conturi distincte;
    `total` este păstrat pentru compatibilitate istorică.
    """
    agg = {r['categorie']: r for r in persoana.miscari.values('categorie').annotate(s=Sum('suma'))}
    permise_coduri = {c['cod'] for c in persoana.categorii_permise()}
    cu_miscari = {cod for cod in agg.keys()}
    vizibile = [c for c in CATEGORII_META if c['cod'] in permise_coduri or c['cod'] in cu_miscari]

    rez = []
    total = Decimal('0')
    datorie_firma = Decimal('0')
    de_recuperat = Decimal('0')
    for meta in vizibile:
        stat = _categorie_stats(persoana, meta, agg)
        rez.append(stat)
        total += stat['sold']
        if stat['sold'] > 0:
            datorie_firma += stat['sold']
        elif stat['sold'] < 0:
            de_recuperat += abs(stat['sold'])

    return {
        'categorii': rez,
        'total': total,
        'datorie_firma': datorie_firma,
        'de_recuperat': de_recuperat,
    }


def solduri_pe_roluri(persoana: Persoana) -> dict:
    """Grupează conturile și soldurile strict pe rolurile persoanei (salariat / administrator / asociat)."""
    base = solduri(persoana)
    roluri_obj = {r.rol: r for r in persoana.roluri_definite.all()}
    roluri_active = persoana.roluri_active()

    # Ordine de afișare: rolurile definite + general (dacă are mișcări sau e util)
    sectiuni_coduri = list(roluri_active)
    for cat in base['categorii']:
        rol_cat = cat['rol']
        if rol_cat not in sectiuni_coduri and (cat['nr'] > 0 or not roluri_active):
            sectiuni_coduri.append(rol_cat)

    sectiuni = []
    for rcod in sectiuni_coduri:
        conturi = [c for c in base['categorii'] if c['rol'] == rcod]
        if not conturi:
            continue
        r_obj = roluri_obj.get(rcod)
        datorie = sum((c['sold'] for c in conturi if c['sold'] > 0), Decimal('0'))
        recuperat = sum((abs(c['sold']) for c in conturi if c['sold'] < 0), Decimal('0'))
        sectiuni.append({
            'cod': rcod,
            'eticheta': ROLURI_DICT.get(rcod, 'Decontări generale (461 / 462)'),
            'activ': r_obj.activ if r_obj else True,
            'detalii': {
                'nr_contract': r_obj.nr_contract if r_obj else '',
                'functie': r_obj.functie if r_obj else '',
                'remuneratie_bruta': str(r_obj.remuneratie_bruta) if (r_obj and r_obj.remuneratie_bruta is not None) else None,
                'procent_participare': str(r_obj.procent_participare) if (r_obj and r_obj.procent_participare is not None) else None,
                'capital_subscris': str(r_obj.capital_subscris) if (r_obj and r_obj.capital_subscris is not None) else None,
            } if r_obj else None,
            'conturi': conturi,
            'datorie_firma': datorie,
            'de_recuperat': recuperat,
        })

    return {
        'sectiuni': sectiuni,
        'categorii': base['categorii'],
        'datorie_firma': base['datorie_firma'],
        'de_recuperat': base['de_recuperat'],
        'total': base['total'],
    }


def registru(persoana: Persoana, categorie: str = '', rol: str = '') -> list[dict]:
    """Mișcările în ordine cronologică, cu soldul curent (pe categorie/rol dacă e filtrat)."""
    qs = persoana.miscari.select_related('tranzactie', 'tranzactie__cont', 'obligatie')
    if categorie:
        qs = qs.filter(categorie=categorie)
    elif rol:
        coduri = [c['cod'] for c in CATEGORII_META if c['rol'] == rol]
        if coduri:
            qs = qs.filter(categorie__in=coduri)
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


def _alege_permisa(persoana: Persoana | None, candidat: str, fallback_list: list[str]) -> str:
    if persoana is None or persoana.permite_categorie(candidat):
        return candidat
    for alt in fallback_list:
        if persoana.permite_categorie(alt):
            return alt
    permise = persoana.categorii_permise()
    return permise[0]['cod'] if permise else 'alte'


def propune_categorie(t: TranzactieBancara, persoana: Persoana | None = None) -> tuple[str, str]:
    """(categorie, motiv) — ține cont de descriere/referință și de rolurile active ale persoanei."""
    text = normalizeaza(f'{t.descriere} {t.referinta}')
    intrare = t.suma > 0
    roluri = set(persoana.roluri_active()) if persoana else set()

    if 'mandat' in text or 'indemniz' in text:
        cat = _alege_permisa(persoana, 'indemnizatie_mandat', ['salariu', 'alte'])
        return cat, 'în descriere apare „mandat / indemnizație”'
    if 'salar' in text or 'lichidare' in text:
        if 'administrator' in roluri and 'salariat' not in roluri:
            return 'indemnizatie_mandat', 'indemnizație asimilată salariului (administrator)'
        if ('avans' in text or 'chenzin' in text) and (persoana is None or persoana.permite_categorie('avans_salariu')):
            return 'avans_salariu', 'avans salariu (chenzina I)'
        cat = _alege_permisa(persoana, 'salariu', ['indemnizatie_mandat', 'alte'])
        return cat, 'în descriere apare „salariu”'
    if 'dividend' in text:
        cat = _alege_permisa(persoana, 'dividende', ['imprumut_asociat', 'alte'])
        return cat, 'în descriere apare „dividend”'
    if 'doband' in text:
        cat = _alege_permisa(persoana, 'dobanda_asociat', ['imprumut_asociat', 'alte'])
        return cat, 'în descriere apare „dobândă”'
    if 'capital' in text:
        cat = _alege_permisa(persoana, 'capital_social', ['imprumut_asociat', 'alte'])
        return cat, 'în descriere apare „capital”'
    if 'avans' in text:
        cat = _alege_permisa(persoana, 'avans_decontare', ['avans_salariu', 'cheltuieli_personal', 'alte'])
        return cat, ('restituire avans' if intrare else 'avans acordat') + ' (cuvântul „avans”)'
    if 'rest de plata' in text or 'decont' in text:
        cat = _alege_permisa(persoana, 'cheltuieli_personal', ['avans_decontare', 'alte'])
        return cat, 'rest de plată / decont'
    if 'imprumut' in text or 'rambursare' in text or 'creditare' in text:
        cat = _alege_permisa(persoana, 'imprumut_asociat', ['cheltuieli_personal', 'alte'])
        return cat, ('împrumut' if intrare else 'rambursare') + ' (cuvântul din descriere)'

    if roluri:
        if 'asociat' in roluri:
            return 'imprumut_asociat', 'asociat — bani intrați (4551)' if intrare else 'asociat — plată / rambursare (4551)'
        if 'salariat' in roluri:
            if intrare:
                return 'avans_decontare', 'restituire avans de la salariat (542)'
            return 'avans_decontare', 'plată spre justificare către salariat (542)'
        if 'administrator' in roluri:
            if intrare:
                return 'avans_decontare', 'restituire de la administrator (542)'
            return 'indemnizatie_mandat', 'plată către administrator (421.MANDAT)'

    return 'imprumut_asociat', 'bani intrați de la persoană' if intrare else 'plată către persoană'


def propuneri(firma) -> list[dict]:
    """Tranzacții nealocate care par să privească o persoană: [{t, persoana, categorie, motiv}]."""
    persoane = list(
        Persoana.objects.filter(firma=firma, activ=True).prefetch_related('roluri_definite')
    )
    if not persoane:
        return []
    out = []
    qs = (
        TranzactieBancara.objects.filter(firma=firma, stare__in=['nepotrivita'])
        .filter(miscari_sold__isnull=True)
        .select_related('cont')
        .order_by('-data', '-id')
    )
    for t in qs:
        p = persoana_pentru(t, persoane)
        if p:
            cat, motiv = propune_categorie(t, p)
            out.append({'t': t, 'persoana': p, 'categorie': cat, 'motiv': motiv})
    return out


# ── alocarea unei tranzacții pe categorii ─────────────────────────────────

@transaction.atomic
def aloca_tranzactie(t: TranzactieBancara, persoana: Persoana, alocari: list[tuple[str, Decimal]], user=None) -> None:
    """Alocă ÎNTREAGA tranzacție persoanei, împărțită pe categorii permise de rolurile ei."""
    if t.firma_id != persoana.firma_id:
        raise ValueError('Persoana nu aparține firmei tranzacției.')
    if t.miscari_sold.exists():
        raise ValueError('Tranzacția este deja alocată unei persoane.')
    if t.stare not in ('nepotrivita',):
        raise ValueError('Tranzacția are deja o altă stare; redeschide-o întâi.')
    if not alocari:
        raise ValueError('Alege cel puțin o categorie și o sumă.')

    total = Decimal('0')
    for cat, suma in alocari:
        meta = CATEGORII_BY_CODE.get(cat)
        if not meta:
            raise ValueError('Categorie necunoscută.')
        if not persoana.permite_categorie(cat):
            raise ValueError(
                f'Categoria „{meta["eticheta"]}” nu este compatibilă cu rolurile active ale persoanei ({persoana.roluri_display()}).'
            )
        if Decimal(suma) <= 0:
            raise ValueError('Sumele alocate trebuie să fie pozitive.')
        total += Decimal(suma)
    if abs(total - abs(t.suma)) > TOL:
        raise ValueError(f'Suma alocată ({total:.2f}) trebuie să fie egală cu tranzacția ({abs(t.suma):.2f}).')

    semn = 1 if t.suma > 0 else -1
    for cat, suma in alocari:
        meta = CATEGORII_BY_CODE[cat]
        MiscareSold.objects.create(
            firma=t.firma,
            persoana=persoana,
            data=t.data_contabila,
            rol=meta['rol'],
            categorie=cat,
            suma=semn * Decimal(suma).quantize(TOL),
            descriere=(t.referinta or t.descriere or t.contrapartida)[:255],
            tranzactie=t,
            creat_de=user if getattr(user, 'pk', None) else None,
        )
    t.stare = 'asociat'
    t.nota = f'decontare cu {persoana.nume}'
    t.save(update_fields=['stare', 'nota'])


@transaction.atomic
def desface_tranzactie(t: TranzactieBancara) -> None:
    t.miscari_sold.all().delete()
    if t.stare == 'asociat':
        t.stare, t.nota = 'nepotrivita', ''
        t.save(update_fields=['stare', 'nota'])
