"""Servicii pentru solduri inițiale, note contabile, fișă de cont și balanță de verificare."""
from __future__ import annotations

import calendar
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Q, Sum

from ..models import (
    ContContabil,
    LinieNotaContabila,
    NotaContabila,
    PerioadaContabila,
    SoldInitial,
)

Z = Decimal('0.00')
TOL = Decimal('0.01')


def _r2(v) -> Decimal:
    return Decimal(v or 0).quantize(TOL, rounding=ROUND_HALF_UP)


def perioada_este_inchisa(firma, data: dt.date) -> bool:
    return PerioadaContabila.objects.filter(
        firma=firma, an=data.year, luna=data.month, inchisa=True
    ).exists()


def verifica_perioada_deschisa(firma, data: dt.date) -> None:
    if perioada_este_inchisa(firma, data):
        raise ValueError(f'Luna {data:%m.%Y} este închisă; redeschide perioada înainte de a modifica notele.')


def rezolva_sau_creeaza_analitic(firma, cod: str) -> ContContabil:
    """Găsește contul comun sau analiticul firmei; dacă are format `PARINTE.SUFIX`, îl creează automat ca analitic."""
    cod_norm = (cod or '').strip().upper()
    cont = ContContabil.rezolva_cod(firma, cod_norm)
    if cont:
        return cont
    if '.' in cod_norm:
        baza_cod = cod_norm.split('.', 1)[0]
        parinte = ContContabil.rezolva_cod(firma, baza_cod)
        if parinte:
            return ContContabil.objects.create(
                firma=firma,
                cod=cod_norm,
                denumire=f'{parinte.denumire} ({cod_norm.split(".", 1)[1]})',
                clasa=parinte.clasa,
                tip=parinte.tip,
                parinte=parinte,
                este_sistem=False,
                activ=True,
            )
    raise ValueError(f'Contul contabil „{cod_norm}” nu există în planul de conturi.')


@transaction.atomic
def creeaza_nota(
    *,
    firma,
    data: dt.date,
    explicatie: str,
    linii: list[dict],
    tip: str = 'manual',
    nr_document: str = '',
    sursa_tip: str = '',
    sursa_id: int | None = None,
    user=None,
    ignora_blocaj: bool = False,
) -> NotaContabila:
    """Validează și salvează o notă contabilă cu linii D=C."""
    if not ignora_blocaj:
        verifica_perioada_deschisa(firma, data)
    if not linii:
        raise ValueError('Nota contabilă trebuie să conțină cel puțin o linie.')

    u = user if getattr(user, 'pk', None) else None
    pregatite = []
    for idx, l in enumerate(linii, start=1):
        cd = l.get('cont_debit')
        cc = l.get('cont_credit')
        if isinstance(cd, str):
            cd = rezolva_sau_creeaza_analitic(firma, cd)
        elif isinstance(cd, int):
            cd = ContContabil.pentru_firma(firma).filter(pk=cd).first()
        if isinstance(cc, str):
            cc = rezolva_sau_creeaza_analitic(firma, cc)
        elif isinstance(cc, int):
            cc = ContContabil.pentru_firma(firma).filter(pk=cc).first()
        if not cd or not cc:
            raise ValueError(f'Linia {idx}: selectează ambele conturi (Debit și Credit).')
        if cd.pk == cc.pk:
            raise ValueError(f'Linia {idx}: contul debitor și contul creditor nu pot fi identice ({cd.cod}).')
        suma = _r2(l.get('suma'))
        if suma == 0:
            raise ValueError(f'Linia {idx}: suma trebuie să fie diferită de zero.')
        pregatite.append({
            'ordine': idx,
            'cont_debit': cd,
            'cont_credit': cc,
            'suma': suma,
            'explicatie': str(l.get('explicatie') or '')[:255],
        })

    nota = NotaContabila.objects.create(
        firma=firma,
        numar=NotaContabila.urmatorul_numar(firma, data.year),
        data=data,
        tip=tip,
        nr_document=nr_document[:80],
        explicatie=(explicatie or 'Notă contabilă')[:255],
        sursa_tip=sursa_tip[:40],
        sursa_id=sursa_id,
        creat_de=u,
    )
    LinieNotaContabila.objects.bulk_create([
        LinieNotaContabila(nota=nota, **item) for item in pregatite
    ])
    return nota


@transaction.atomic
def salveaza_solduri_initiale(
    firma,
    data: dt.date,
    randuri: list[dict],
    inlocuieste_tot: bool = False,
) -> dict:
    """Salvează soldurile inițiale la `data` și returnează totalurile D/C + diferența."""
    if inlocuieste_tot:
        SoldInitial.objects.filter(firma=firma, data=data).delete()

    for r in randuri:
        cont = r.get('cont')
        if isinstance(cont, str):
            cont = ContContabil.rezolva_cod(firma, cont)
        elif isinstance(cont, int):
            cont = ContContabil.pentru_firma(firma).filter(pk=cont).first()
        if not cont:
            continue
        d = _r2(r.get('debit'))
        c = _r2(r.get('credit'))
        obs = str(r.get('observatii') or '')[:255]
        if d < 0 or c < 0:
            raise ValueError(f'Contul {cont.cod}: soldurile inițiale nu pot fi negative.')
        if d == 0 and c == 0:
            SoldInitial.objects.filter(firma=firma, data=data, cont=cont).delete()
        else:
            SoldInitial.objects.update_or_create(
                firma=firma,
                data=data,
                cont=cont,
                defaults={'debit': d, 'credit': c, 'observatii': obs},
            )

    agg = SoldInitial.objects.filter(firma=firma, data=data).aggregate(td=Sum('debit'), tc=Sum('credit'))
    td = _r2(agg['td'])
    tc = _r2(agg['tc'])
    return {
        'data': data,
        'total_debit': td,
        'total_credit': tc,
        'diferenta': td - tc,
        'echilibrat': abs(td - tc) <= TOL,
    }


def _ultima_data_si(firma, pana_la: dt.date) -> dt.date | None:
    return (
        SoldInitial.objects.filter(firma=firma, data__lte=pana_la)
        .order_by('-data')
        .values_list('data', flat=True)
        .first()
    )


def calculeaza_balanta(
    firma,
    an: int,
    luna: int,
    ascunde_zero: bool = True,
) -> dict:
    """Balanța de verificare pe lună cu 5 perechi de coloane (SI, Rulaje Prec, Rulaje Cur, Total Sume, Sold Final)."""
    luna_start = dt.date(an, luna, 1)
    luna_end = dt.date(an, luna, calendar.monthrange(an, luna)[1])
    data_si = _ultima_data_si(firma, luna_end)

    si_map: dict[int, tuple[Decimal, Decimal]] = {}
    if data_si:
        for s in SoldInitial.objects.filter(firma=firma, data=data_si):
            si_map[s.cont_id] = (_r2(s.debit), _r2(s.credit))

    # Rulaje precedente: de la data_si (inclusiv) până înainte de luna curentă
    prec_qs = LinieNotaContabila.objects.filter(nota__firma=firma, nota__data__lt=luna_start)
    if data_si:
        prec_qs = prec_qs.filter(nota__data__gte=data_si)
    prec_d_map = {r['cont_debit_id']: _r2(r['s']) for r in prec_qs.values('cont_debit_id').annotate(s=Sum('suma'))}
    prec_c_map = {r['cont_credit_id']: _r2(r['s']) for r in prec_qs.values('cont_credit_id').annotate(s=Sum('suma'))}

    # Rulaje curente ale lunii selectate
    cur_qs = LinieNotaContabila.objects.filter(nota__firma=firma, nota__data__range=(luna_start, luna_end))
    cur_d_map = {r['cont_debit_id']: _r2(r['s']) for r in cur_qs.values('cont_debit_id').annotate(s=Sum('suma'))}
    cur_c_map = {r['cont_credit_id']: _r2(r['s']) for r in cur_qs.values('cont_credit_id').annotate(s=Sum('suma'))}

    conturi = list(ContContabil.pentru_firma(firma))
    vizibile_ids = set(si_map) | set(prec_d_map) | set(prec_c_map) | set(cur_d_map) | set(cur_c_map)

    randuri = []
    tot = {
        'si_d': Z, 'si_c': Z,
        'prec_d': Z, 'prec_c': Z,
        'cur_d': Z, 'cur_c': Z,
        'tot_d': Z, 'tot_c': Z,
        'sf_d': Z, 'sf_c': Z,
    }
    clase_tot: dict[int, dict[str, Decimal]] = {}

    for c in conturi:
        if ascunde_zero and c.pk not in vizibile_ids:
            continue
        si_d, si_c = si_map.get(c.pk, (Z, Z))
        prec_d = prec_d_map.get(c.pk, Z)
        prec_c = prec_c_map.get(c.pk, Z)
        cur_d = cur_d_map.get(c.pk, Z)
        cur_c = cur_c_map.get(c.pk, Z)

        tot_d = si_d + prec_d + cur_d
        tot_c = si_c + prec_c + cur_c
        diff = tot_d - tot_c
        sf_d = diff if diff > 0 else Z
        sf_c = -diff if diff < 0 else Z

        if ascunde_zero and all(v == Z for v in (si_d, si_c, prec_d, prec_c, cur_d, cur_c, sf_d, sf_c)):
            continue

        row = {
            'id': c.pk,
            'cod': c.cod,
            'denumire': c.denumire,
            'clasa': c.clasa,
            'tip': c.tip,
            'este_comun': c.este_comun,
            'si_d': si_d, 'si_c': si_c,
            'prec_d': prec_d, 'prec_c': prec_c,
            'cur_d': cur_d, 'cur_c': cur_c,
            'tot_d': tot_d, 'tot_c': tot_c,
            'sf_d': sf_d, 'sf_c': sf_c,
        }
        randuri.append(row)

        ct = clase_tot.setdefault(c.clasa, {k: Z for k in tot})
        for k in tot:
            tot[k] += row[k]
            ct[k] += row[k]

    echilibrat = (
        abs(tot['si_d'] - tot['si_c']) <= TOL
        and abs(tot['prec_d'] - tot['prec_c']) <= TOL
        and abs(tot['cur_d'] - tot['cur_c']) <= TOL
        and abs(tot['tot_d'] - tot['tot_c']) <= TOL
        and abs(tot['sf_d'] - tot['sf_c']) <= TOL
    )

    return {
        'an': an,
        'luna': luna,
        'luna_start': luna_start,
        'luna_end': luna_end,
        'data_si': data_si,
        'randuri': randuri,
        'clase_tot': clase_tot,
        'totaluri': tot,
        'echilibrat': echilibrat,
    }


def fisa_cont(
    firma,
    cont: ContContabil,
    data_start: dt.date,
    data_end: dt.date,
) -> dict:
    """Fișa de cont cronologică între `data_start` și `data_end`, cu sold inițial și sold curent."""
    data_si = _ultima_data_si(firma, data_start)
    si_d = si_c = Z
    if data_si:
        s_obj = SoldInitial.objects.filter(firma=firma, data=data_si, cont=cont).first()
        if s_obj:
            si_d, si_c = _r2(s_obj.debit), _r2(s_obj.credit)

    inainte_qs = LinieNotaContabila.objects.filter(nota__firma=firma, nota__data__lt=data_start)
    if data_si:
        inainte_qs = inainte_qs.filter(nota__data__gte=data_si)
    prec_d = _r2(inainte_qs.filter(cont_debit=cont).aggregate(s=Sum('suma'))['s'])
    prec_c = _r2(inainte_qs.filter(cont_credit=cont).aggregate(s=Sum('suma'))['s'])

    sold_initial_net = (si_d - si_c) + (prec_d - prec_c)
    sold_curent = sold_initial_net

    linii_qs = (
        LinieNotaContabila.objects.filter(
            Q(cont_debit=cont) | Q(cont_credit=cont),
            nota__firma=firma,
            nota__data__range=(data_start, data_end),
        )
        .select_related('nota', 'cont_debit', 'cont_credit')
        .order_by('nota__data', 'nota__numar', 'ordine', 'id')
    )

    miscari = []
    rulaj_d = rulaj_c = Z
    for l in linii_qs:
        este_debit = l.cont_debit_id == cont.pk
        d = _r2(l.suma) if este_debit else Z
        c = _r2(l.suma) if not este_debit else Z
        rulaj_d += d
        rulaj_c += c
        sold_curent += d - c
        corespondent = l.cont_credit if este_debit else l.cont_debit
        miscari.append({
            'id': l.pk,
            'nota_id': l.nota_id,
            'numar': l.nota.numar,
            'data': l.nota.data,
            'nr_document': l.nota.nr_document,
            'explicatie': l.explicatie or l.nota.explicatie,
            'corespondent_cod': corespondent.cod,
            'corespondent_denumire': corespondent.denumire,
            'debit': d,
            'credit': c,
            'sold': sold_curent,
        })

    return {
        'cont': cont,
        'data_start': data_start,
        'data_end': data_end,
        'sold_initial_net': sold_initial_net,
        'rulaj_debit': rulaj_d,
        'rulaj_credit': rulaj_c,
        'sold_final_net': sold_curent,
        'miscari': miscari,
    }
