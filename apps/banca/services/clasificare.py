"""Clasificarea automată a tranzacțiilor care NU au nevoie de document sau sunt deja justificate.

Reguli încorporate:
  1. comisioane și dobânzi bancare (tip „FEE", „Service Fee", „Interest adjustment") → ignorată;
  2. transferuri între conturile proprii (IBAN-ul contrapartidei e alt cont al aceleiași firme) → ignorată.
Reguli ale utilizatorului (`RegulaBanca`): text conținut într-un câmp → ignorată / justificat.
Se aplică doar tranzacțiilor încă „nepotrivite" și nu atinge niciodată potrivirile confirmate.
"""
from __future__ import annotations

from ..models import ContBancar, RegulaBanca, TranzactieBancara
from . import mapare as mp
from .citire import normalizeaza


def _valoare_camp(t: TranzactieBancara, camp: str) -> str:
    return {'contrapartida': t.contrapartida, 'descriere': t.descriere, 'tip': t.tip,
            'iban': t.iban_contrapartida}.get(camp, '')


def clasifica(firma, tranzactii=None) -> dict:
    """Aplică regulile pe tranzacțiile nepotrivite. Întoarce {'proprii': n, 'comisioane': n, 'reguli': n}."""
    qs = tranzactii if tranzactii is not None else TranzactieBancara.objects.filter(firma=firma, stare='nepotrivita')
    ibanuri_proprii = set(ContBancar.objects.filter(firma=firma).values_list('iban', flat=True))
    reguli = list(RegulaBanca.objects.filter(firma=firma, activa=True))
    rez = {'proprii': 0, 'comisioane': 0, 'reguli': 0}
    de_salvat = []
    for t in qs:
        if t.stare != 'nepotrivita':
            continue
        if t.iban_contrapartida and t.iban_contrapartida in ibanuri_proprii and t.iban_contrapartida != t.cont.iban:
            t.stare, t.nota = 'ignorata', 'transfer între conturile proprii'
            rez['proprii'] += 1
        elif normalizeaza(t.tip) in mp.TIPURI_COMISION:
            t.stare, t.nota = 'ignorata', 'comision / dobândă bancară'
            rez['comisioane'] += 1
        else:
            for r in reguli:
                if normalizeaza(r.contine) and normalizeaza(r.contine) in normalizeaza(_valoare_camp(t, r.camp)):
                    t.stare, t.nota = r.actiune, (r.nota or r.contine)[:255]
                    rez['reguli'] += 1
                    break
            else:
                continue
        de_salvat.append(t)
    TranzactieBancara.objects.bulk_update(de_salvat, ['stare', 'nota'], batch_size=500)
    return rez
