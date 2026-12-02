import calendar
import datetime as dt
from decimal import Decimal

from django.db import transaction

from apps.facturare.models import Factura, LinieFactura, SerieFactura

from .models import Contract


def calculeaza_urmatoarea_data(
    data_baza: dt.date,
    periodicitate: str,
    zi: int | None = None,
) -> dt.date | None:
    """Calculează data următoarei facturări pentru un contract recurent."""
    luni_add = {'lunar': 1, 'trimestrial': 3, 'anual': 12}.get(periodicitate)
    if not luni_add:
        return None
    target_zi = max(1, min(31, zi or data_baza.day))
    total_luni = (data_baza.year * 12 + (data_baza.month - 1)) + luni_add
    an = total_luni // 12
    luna = (total_luni % 12) + 1
    max_zi = calendar.monthrange(an, luna)[1]
    return dt.date(an, luna, min(target_zi, max_zi))


@transaction.atomic
def genereaza_factura(
    contract: Contract,
    data_emitere: dt.date | None = None,
    emite_direct: bool = False,
    serie: SerieFactura | None = None,
) -> Factura:
    """Generează o factură (ciornă sau emisă) din datele și liniile unui contract de client."""
    if contract.directie != 'client':
        raise ValueError('Se pot genera facturi doar din contractele cu clienții.')
    if not contract.client_id:
        raise ValueError('Asociază mai întâi un client din nomenclator pe acest contract.')

    if serie is None:
        serie = (
            SerieFactura.objects.filter(firma=contract.firma, implicita=True).first()
            or SerieFactura.objects.filter(firma=contract.firma).first()
        )
    if serie is None:
        raise ValueError('Firma nu are nicio serie de factură configurată.')

    data_em = data_emitere or dt.date.today()
    scadenta = data_em + dt.timedelta(days=contract.termen_plata_zile or 0)
    obs = f'Conform contract {contract.numar} / {contract.data_incheiere:%d.%m.%Y}'

    linii = list(contract.linii.all())
    if not linii and (contract.valoare is None or contract.valoare <= 0):
        raise ValueError('Contractul nu are linii de facturare sau valoare periodică configurată.')

    factura = Factura.objects.create(
        firma=contract.firma,
        client=contract.client,
        tip='380',
        serie=serie,
        data_emitere=data_em,
        data_scadenta=scadenta,
        moneda=contract.moneda,
        contract=contract,
        observatii=obs,
    )

    platitor = contract.firma.platitor_tva
    if linii:
        for l in linii:
            LinieFactura.objects.create(
                factura=factura,
                denumire=l.denumire,
                um=l.um,
                cantitate=l.cantitate,
                pret_unitar=l.pret_unitar,
                cota_tva=l.cota_tva if platitor else Decimal('0'),
            )
    else:
        LinieFactura.objects.create(
            factura=factura,
            denumire=contract.obiect,
            um='MON',
            cantitate=Decimal('1'),
            pret_unitar=contract.valoare,
            cota_tva=Decimal('21') if platitor else Decimal('0'),
        )

    if emite_direct:
        factura.emite()

    contract.ultima_facturare = data_em
    if contract.periodicitate != 'unic':
        contract.urmatoarea_facturare = calculeaza_urmatoarea_data(
            data_em, contract.periodicitate, contract.zi_facturare
        )
    contract.save(update_fields=['ultima_facturare', 'urmatoarea_facturare', 'actualizat_la'])
    return factura


def alerte_contracte(firma, azi: dt.date | None = None) -> dict:
    """Returnează contractele care expiră curând/expirate și pe cele scadente de facturat."""
    if firma is None:
        return {'expira': [], 'de_facturat': [], 'total': 0}
    azi = azi or dt.date.today()
    active = list(
        Contract.objects.filter(firma=firma, stare='activ').select_related('client')
    )
    expira = [
        c for c in active
        if c.data_sfarsit is not None and (c.data_sfarsit - azi).days <= c.zile_preaviz
    ]
    expira.sort(key=lambda c: c.data_sfarsit)

    de_facturat = [
        c for c in active
        if c.directie == 'client'
        and c.periodicitate != 'unic'
        and c.urmatoarea_facturare is not None
        and c.urmatoarea_facturare <= azi
    ]
    de_facturat.sort(key=lambda c: c.urmatoarea_facturare)

    distinct_ids = {c.pk for c in expira} | {c.pk for c in de_facturat}
    return {'expira': expira, 'de_facturat': de_facturat, 'total': len(distinct_ids)}
