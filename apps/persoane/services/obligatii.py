"""Motor de calcul fiscal și generare obligații + note contabile pe roluri (CIM, mandat, dividende, dobândă, decont)."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from ..models import MiscareSold, ObligatiePersoana, Persoana

LEU = Decimal('1')
BANI = Decimal('0.01')


def _r2(v: Decimal) -> Decimal:
    return Decimal(v).quantize(BANI, rounding=ROUND_HALF_UP)


def _r_leu(v: Decimal) -> Decimal:
    return Decimal(v).quantize(LEU, rounding=ROUND_HALF_UP)


def calculeaza_taxe_salariale(
    brut: Decimal,
    cota_cas: Decimal = Decimal('25'),
    cota_cass: Decimal = Decimal('10'),
    cota_impozit: Decimal = Decimal('10'),
    cota_cam: Decimal = Decimal('2.25'),
    deducere_personala: Decimal = Decimal('0'),
) -> dict[str, Decimal]:
    """Calculează reținerile salariale / mandat și CAM (rotunjite la leu, ajustabile manual în formular)."""
    brut = _r2(brut)
    cas = _r_leu(brut * cota_cas / Decimal('100'))
    cass = _r_leu(brut * cota_cass / Decimal('100'))
    baza_imp = max(Decimal('0'), brut - cas - cass - deducere_personala)
    impozit = _r_leu(baza_imp * cota_impozit / Decimal('100'))
    cam = _r_leu(brut * cota_cam / Decimal('100'))
    net = _r2(brut - cas - cass - impozit)
    return {
        'brut': brut,
        'cas': cas,
        'cass': cass,
        'impozit': impozit,
        'cam': cam,
        'net': net,
    }


def _verifica_rol(persoana: Persoana, rol_necesar: str) -> None:
    if rol_necesar == 'general':
        return
    active = set(persoana.roluri_active())
    if active and rol_necesar not in active:
        raise ValueError(
            f'Persoana {persoana.nume} nu are activ rolul necesar ({rol_necesar}) pentru acest tip de obligație.'
        )


@transaction.atomic
def inregistreaza_obligatie(
    *,
    firma,
    persoana: Persoana,
    tip: str,
    data: dt.date,
    suma_bruta: Decimal,
    luna_referinta: str = '',
    nr_document: str = '',
    descriere: str = '',
    cas: Decimal | None = None,
    cass: Decimal | None = None,
    impozit: Decimal | None = None,
    cam: Decimal | None = None,
    cota_impozit: Decimal = Decimal('10'),
    avans_retinut: Decimal = Decimal('0'),
    mod_decont: str = 'justifica_avans',
    user=None,
) -> ObligatiePersoana:
    """Creează o `ObligatiePersoana`, construiește notele contabile `Debit = Credit` și scrie în `MiscareSold`."""
    if persoana.firma_id != firma.pk:
        raise ValueError('Persoana nu aparține firmei active.')

    suma_bruta = _r2(suma_bruta)
    if suma_bruta <= 0:
        raise ValueError('Suma brută trebuie să fie strict pozitivă.')

    rol_cerut = ObligatiePersoana.TIP_ROL.get(tip)
    if not rol_cerut:
        raise ValueError('Tip de obligație necunoscut.')
    _verifica_rol(persoana, rol_cerut)

    u = user if getattr(user, 'pk', None) else None
    linii: list[dict] = []
    cas_v = _r2(cas) if cas is not None else Decimal('0')
    cass_v = _r2(cass) if cass is not None else Decimal('0')
    imp_v = _r2(impozit) if impozit is not None else Decimal('0')
    cam_v = _r2(cam) if cam is not None else Decimal('0')
    av_v = _r2(avans_retinut or 0)

    if tip in ('stat_salariu', 'stat_mandat'):
        calc = calculeaza_taxe_salariale(suma_bruta)
        if cas is None:
            cas_v = calc['cas']
        if cass is None:
            cass_v = calc['cass']
        if impozit is None:
            imp_v = _r_leu(max(Decimal('0'), suma_bruta - cas_v - cass_v) * Decimal('0.10'))
        if cam is None:
            cam_v = calc['cam']
        net_calculat = _r2(suma_bruta - cas_v - cass_v - imp_v)
        if net_calculat < 0:
            raise ValueError('Reținerile depășesc suma brută.')
        if tip == 'stat_mandat':
            av_v = Decimal('0')
        elif av_v < 0 or av_v > net_calculat:
            raise ValueError('Avansul reținut trebuie să fie între 0 și salariul net.')

        cont_pers = '421' if tip == 'stat_salariu' else '421.MANDAT'
        categorie_pers = 'salariu' if tip == 'stat_salariu' else 'indemnizatie_mandat'
        rol_final = 'salariat' if tip == 'stat_salariu' else 'administrator'
        rest_plata = _r2(net_calculat - av_v)

        linii.append({'debit': '641', 'credit': cont_pers, 'suma': str(suma_bruta), 'explicatie': 'Remunerație brută'})
        if cas_v > 0:
            linii.append({'debit': cont_pers, 'credit': '4315', 'suma': str(cas_v), 'explicatie': 'CAS 25%'})
        if cass_v > 0:
            linii.append({'debit': cont_pers, 'credit': '4316', 'suma': str(cass_v), 'explicatie': 'CASS 10%'})
        if imp_v > 0:
            linii.append({'debit': cont_pers, 'credit': '444', 'suma': str(imp_v), 'explicatie': 'Impozit pe venit 10%'})
        if av_v > 0:
            linii.append({'debit': cont_pers, 'credit': '425', 'suma': str(av_v), 'explicatie': 'Regularizare avans chenzina I'})
        if cam_v > 0:
            linii.append({'debit': '646', 'credit': '436', 'suma': str(cam_v), 'explicatie': 'Contribuție asiguratorie pentru muncă'})

        desc_auto = descriere or (
            f"{'Stat salariu' if tip == 'stat_salariu' else 'Indemnizație mandat'} {luna_referinta or data.strftime('%m.%Y')}"
            f" (brut {suma_bruta:.2f})"
        )
        ob = ObligatiePersoana.objects.create(
            firma=firma, persoana=persoana, tip=tip, rol=rol_final, data=data,
            luna_referinta=luna_referinta, nr_document=nr_document, descriere=desc_auto[:255],
            suma_bruta=suma_bruta, cas=cas_v, cass=cass_v, impozit=imp_v, cam=cam_v,
            avans_retinut=av_v, suma_neta=rest_plata, linii_contabile=linii, creat_de=u,
        )
        if rest_plata > 0:
            MiscareSold.objects.create(
                firma=firma, persoana=persoana, data=data, rol=rol_final,
                categorie=categorie_pers, suma=rest_plata, descriere=desc_auto[:255],
                obligatie=ob, creat_de=u,
            )
        if av_v > 0:
            MiscareSold.objects.create(
                firma=firma, persoana=persoana, data=data, rol='salariat',
                categorie='avans_salariu', suma=av_v,
                descriere=f'Regularizare avans din {desc_auto}'[:255],
                obligatie=ob, creat_de=u,
            )
        return ob

    if tip in ('dividende', 'dobanda_imprumut'):
        if impozit is None:
            imp_v = _r2(suma_bruta * _r2(cota_impozit) / Decimal('100'))
        if imp_v < 0 or imp_v > suma_bruta:
            raise ValueError('Impozitul reținut trebuie să fie între 0 și suma brută.')
        net_v = _r2(suma_bruta - imp_v)

        if tip == 'dividende':
            cont_datorie, cat = '457', 'dividende'
            linii.append({'debit': '1171', 'credit': '457', 'suma': str(suma_bruta), 'explicatie': 'Repartizare dividende brute'})
            if imp_v > 0:
                linii.append({'debit': '457', 'credit': '446', 'suma': str(imp_v), 'explicatie': 'Impozit pe dividende reținut la sursă'})
            desc_auto = descriere or f'Dividende {luna_referinta or data.year} (brut {suma_bruta:.2f}, impozit {imp_v:.2f})'
        else:
            cont_datorie, cat = '4558', 'dobanda_asociat'
            linii.append({'debit': '666', 'credit': '4558', 'suma': str(suma_bruta), 'explicatie': 'Dobândă împrumut asociat'})
            if imp_v > 0:
                linii.append({'debit': '4558', 'credit': '446', 'suma': str(imp_v), 'explicatie': 'Impozit pe dobândă reținut la sursă'})
            desc_auto = descriere or f'Dobândă împrumut {luna_referinta or data.strftime("%m.%Y")} (brut {suma_bruta:.2f})'

        ob = ObligatiePersoana.objects.create(
            firma=firma, persoana=persoana, tip=tip, rol='asociat', data=data,
            luna_referinta=luna_referinta, nr_document=nr_document, descriere=desc_auto[:255],
            suma_bruta=suma_bruta, impozit=imp_v, suma_neta=net_v, linii_contabile=linii, creat_de=u,
        )
        if net_v > 0:
            MiscareSold.objects.create(
                firma=firma, persoana=persoana, data=data, rol='asociat',
                categorie=cat, suma=net_v, descriere=desc_auto[:255],
                obligatie=ob, creat_de=u,
            )
        return ob

    # tip == 'decont_cheltuieli'
    active = persoana.roluri_active()
    rol_decont = 'salariat' if 'salariat' in active else ('administrator' if 'administrator' in active else 'general')
    if mod_decont == 'fonduri_proprii':
        cat, cont_credit = 'cheltuieli_personal', '462'
        explicatie = 'Cheltuieli plătite din fonduri proprii (de rambursat)'
    else:
        cat, cont_credit = 'avans_decontare', '542'
        explicatie = 'Justificare avans spre decontare'
    linii.append({'debit': '6xx/401', 'credit': cont_credit, 'suma': str(suma_bruta), 'explicatie': explicatie})
    desc_auto = descriere or f'Decont cheltuieli {nr_document or data.strftime("%d.%m.%Y")}'

    ob = ObligatiePersoana.objects.create(
        firma=firma, persoana=persoana, tip=tip, rol=rol_decont, data=data,
        luna_referinta=luna_referinta, nr_document=nr_document, descriere=desc_auto[:255],
        suma_bruta=suma_bruta, suma_neta=suma_bruta, linii_contabile=linii, creat_de=u,
    )
    MiscareSold.objects.create(
        firma=firma, persoana=persoana, data=data, rol=rol_decont,
        categorie=cat, suma=suma_bruta, descriere=desc_auto[:255],
        obligatie=ob, creat_de=u,
    )
    return ob
