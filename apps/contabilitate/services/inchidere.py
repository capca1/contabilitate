"""Închidere de lună: regularizare TVA (4426/4427 -> 4423/4424), închidere clasa 6/7 în 121 și calcul fiscal."""
from __future__ import annotations

import calendar
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from ..models import PerioadaContabila
from .balanta import Z, calculeaza_balanta, creeaza_nota

TOL = Decimal('0.01')


def _r2(v: Decimal) -> Decimal:
    return Decimal(v).quantize(TOL, rounding=ROUND_HALF_UP)


def preview_inchidere(firma, an: int, luna: int) -> dict:
    """Calculează propunerile de închidere TVA, închidere 121 și estimarea fiscală a lunii."""
    bal = calculeaza_balanta(firma, an, luna, ascunde_zero=True)
    randuri = {r['cod']: r for r in bal['randuri']}
    perioada = PerioadaContabila.objects.filter(firma=firma, an=an, luna=luna).first()

    # 1. TVA (4427 colectată - creditor; 4426 deductibilă - debitor)
    r_4427 = randuri.get('4427')
    r_4426 = randuri.get('4426')
    tva_colectata = (r_4427['sf_c'] - r_4427['sf_d']) if r_4427 else Z
    tva_deductibila = (r_4426['sf_d'] - r_4426['sf_c']) if r_4426 else Z
    dif_tva = tva_colectata - tva_deductibila

    # 2. Venituri (clasa 7) și Cheltuieli (clasa 6) neînchise încă
    linii_121_venituri = []
    linii_121_cheltuieli = []
    total_venituri = Z
    total_cheltuieli = Z
    for r in bal['randuri']:
        if r['clasa'] == 7:
            sold_c = r['sf_c'] - r['sf_d']
            if sold_c > 0:
                linii_121_venituri.append({'cod': r['cod'], 'denumire': r['denumire'], 'suma': sold_c, 'debit': r['cod'], 'credit': '121'})
                total_venituri += sold_c
            elif sold_c < 0:
                abs_s = abs(sold_c)
                linii_121_venituri.append({'cod': r['cod'], 'denumire': r['denumire'], 'suma': abs_s, 'debit': '121', 'credit': r['cod']})
                total_venituri -= abs_s
        elif r['clasa'] == 6:
            sold_d = r['sf_d'] - r['sf_c']
            if sold_d > 0:
                linii_121_cheltuieli.append({'cod': r['cod'], 'denumire': r['denumire'], 'suma': sold_d, 'debit': '121', 'credit': r['cod']})
                total_cheltuieli += sold_d
            elif sold_d < 0:
                abs_s = abs(sold_d)
                linii_121_cheltuieli.append({'cod': r['cod'], 'denumire': r['denumire'], 'suma': abs_s, 'debit': r['cod'], 'credit': '121'})
                total_cheltuieli -= abs_s

    # Rulajul curent al clasei 7 și 6 (util și după ce s-a făcut nota 121!)
    cur_venituri = sum((r['cur_c'] - r['cur_d'] for r in bal['randuri'] if r['clasa'] == 7 and r['cod'] not in ('709',)), Z)
    cur_cheltuieli = sum((r['cur_d'] - r['cur_c'] for r in bal['randuri'] if r['clasa'] == 6), Z)
    # Dacă s-a executat deja închiderea în 121, rulajul pe 121 ne arată rezultatul lunii
    if not linii_121_venituri and not linii_121_cheltuieli:
        cur_venituri = sum((r['cur_c'] for r in bal['randuri'] if r['clasa'] == 7), Z)
        cur_cheltuieli = sum((r['cur_d'] for r in bal['randuri'] if r['clasa'] == 6), Z)
        # Scădem nota de închidere din calculul curent ca să nu se anuleze!
        if perioada and perioada.nota_rezultat:
            cur_venituri = sum((l.suma for l in perioada.nota_rezultat.linii.all() if l.cont_credit.cod == '121'), Z)
            cur_cheltuieli = sum((l.suma for l in perioada.nota_rezultat.linii.all() if l.cont_debit.cod == '121'), Z)

    rezultat_luna = cur_venituri - cur_cheltuieli
    impozit_micro_1 = _r2(max(cur_venituri, Z) * Decimal('0.01'))
    impozit_micro_3 = _r2(max(cur_venituri, Z) * Decimal('0.03'))
    impozit_profit_16 = _r2(max(rezultat_luna, Z) * Decimal('0.16'))

    return {
        'an': an,
        'luna': luna,
        'luna_end': bal['luna_end'],
        'inchisa': bool(perioada and perioada.inchisa),
        'nota_tva_id': perioada.nota_tva_id if perioada else None,
        'nota_rezultat_id': perioada.nota_rezultat_id if perioada else None,
        'platitor_tva': firma.platitor_tva,
        'tva': {
            'colectata': tva_colectata,
            'deductibila': tva_deductibila,
            'diferenta': dif_tva,
            'tip': 'de_plata' if dif_tva > 0 else ('de_recuperat' if dif_tva < 0 else 'zero'),
        },
        'inchidere_121': {
            'venituri': linii_121_venituri,
            'cheltuieli': linii_121_cheltuieli,
            'total_venituri': total_venituri,
            'total_cheltuieli': total_cheltuieli,
            'necesara': bool(linii_121_venituri or linii_121_cheltuieli),
        },
        'fiscal': {
            'venituri_luna': cur_venituri,
            'cheltuieli_luna': cur_cheltuieli,
            'rezultat_brut': rezultat_luna,
            'micro_1': impozit_micro_1,
            'micro_3': impozit_micro_3,
            'profit_16': impozit_profit_16,
        },
    }


@transaction.atomic
def executa_inchidere_tva(firma, an: int, luna: int, user=None):
    """Generează nota de regularizare TVA (4427 / 4426 -> 4423 sau 4424) la finalul lunii."""
    if not firma.platitor_tva:
        raise ValueError('Firma este configurată ca neplătitoare de TVA.')
    prev = preview_inchidere(firma, an, luna)
    if prev['inchisa']:
        raise ValueError('Luna este deja închisă.')
    if prev['nota_tva_id']:
        raise ValueError('Regularizarea TVA a fost deja generată pentru această lună.')

    col = prev['tva']['colectata']
    ded = prev['tva']['deductibila']
    linii = []
    # Compensăm minimul dintre colectată și deductibilă: 4427 = 4426
    comun = min(max(col, Z), max(ded, Z))
    if comun > 0:
        linii.append({'cont_debit': '4427', 'cont_credit': '4426', 'suma': comun, 'explicatie': 'Compensare TVA colectată cu deductibilă'})
    if col > ded and (col - ded) > 0:
        linii.append({'cont_debit': '4427', 'cont_credit': '4423', 'suma': col - ded, 'explicatie': 'TVA de plată la buget'})
    elif ded > col and (ded - col) > 0:
        linii.append({'cont_debit': '4424', 'cont_credit': '4426', 'suma': ded - col, 'explicatie': 'TVA de recuperat de la buget'})

    if not linii:
        raise ValueError('Nu există solduri pe 4426 / 4427 pentru regularizare în această lună.')

    nota = creeaza_nota(
        firma=firma,
        data=prev['luna_end'],
        tip='inchidere_tva',
        nr_document=f'TVA-{an}-{luna:02d}',
        explicatie=f'Regularizare TVA luna {luna:02d}.{an}',
        linii=linii,
        sursa_tip='inchidere_tva',
        sursa_id=an * 100 + luna,
        user=user,
    )
    perioada, _ = PerioadaContabila.objects.get_or_create(firma=firma, an=an, luna=luna)
    perioada.nota_tva = nota
    perioada.save(update_fields=['nota_tva'])
    return nota


@transaction.atomic
def executa_inchidere_rezultat(firma, an: int, luna: int, user=None):
    """Închide conturile de venituri (clasa 7) și cheltuieli (clasa 6) în 121 la sfârșitul lunii."""
    prev = preview_inchidere(firma, an, luna)
    if prev['inchisa']:
        raise ValueError('Luna este deja închisă.')
    linii = []
    for v in prev['inchidere_121']['venituri']:
        linii.append({'cont_debit': v['debit'], 'cont_credit': v['credit'], 'suma': v['suma'], 'explicatie': f"Închidere {v['cod']}"})
    for c in prev['inchidere_121']['cheltuieli']:
        linii.append({'cont_debit': c['debit'], 'cont_credit': c['credit'], 'suma': c['suma'], 'explicatie': f"Închidere {c['cod']}"})

    if not linii:
        raise ValueError('Conturile de venituri și cheltuieli au deja sold zero.')

    nota = creeaza_nota(
        firma=firma,
        data=prev['luna_end'],
        tip='inchidere_rezultat',
        nr_document=f'121-{an}-{luna:02d}',
        explicatie=f'Închidere venituri și cheltuieli (121) — {luna:02d}.{an}',
        linii=linii,
        sursa_tip='inchidere_rezultat',
        sursa_id=an * 100 + luna,
        user=user,
    )
    perioada, _ = PerioadaContabila.objects.get_or_create(firma=firma, an=an, luna=luna)
    perioada.nota_rezultat = nota
    perioada.save(update_fields=['nota_rezultat'])
    return nota


@transaction.atomic
def inregistreaza_impozit(firma, an: int, luna: int, regim: str, suma: Decimal, user=None):
    """Înregistrează nota de impozit micro (698 = 4418) sau profit (691 = 4411)."""
    luna_end = dt.date(an, luna, calendar.monthrange(an, luna)[1])
    suma = _r2(suma)
    if suma <= 0:
        raise ValueError('Suma impozitului trebuie să fie pozitivă.')
    if regim == 'profit':
        debit, credit, label = '691', '4411', 'Impozit pe profit'
    else:
        debit, credit, label = '698', '4418', 'Impozit pe veniturile microîntreprinderilor'

    return creeaza_nota(
        firma=firma,
        data=luna_end,
        tip='fiscal',
        nr_document=f'IMP-{an}-{luna:02d}',
        explicatie=f'{label} — {luna:02d}.{an}',
        linii=[{'cont_debit': debit, 'cont_credit': credit, 'suma': suma, 'explicatie': label}],
        user=user,
    )


@transaction.atomic
def seteaza_stare_perioada(firma, an: int, luna: int, inchisa: bool, user=None) -> PerioadaContabila:
    perioada, _ = PerioadaContabila.objects.get_or_create(firma=firma, an=an, luna=luna)
    perioada.inchisa = inchisa
    if inchisa:
        perioada.inchisa_la = timezone.now()
        perioada.inchisa_de = user if getattr(user, 'pk', None) else None
    else:
        perioada.inchisa_la = None
        perioada.inchisa_de = None
    perioada.save(update_fields=['inchisa', 'inchisa_la', 'inchisa_de'])
    return perioada
