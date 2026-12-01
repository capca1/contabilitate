"""Randează PDF-ul unei facturi-model (datele din FacturaCAP0621) într-o tranzacție anulată.

    python scripts/previzualizeaza_pdf.py <fisier_iesire.pdf> [platitor]
"""
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import datetime  # noqa: E402
from decimal import Decimal  # noqa: E402

from django.db import transaction  # noqa: E402

from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura  # noqa: E402
from apps.facturare.services import pdf  # noqa: E402
from apps.firme.models import Firma  # noqa: E402


class _Rollback(Exception):
    pass


iesire = sys.argv[1]
platitor = len(sys.argv) > 2 and sys.argv[2] == 'platitor'
try:
    with transaction.atomic():
        firma = Firma.objects.create(
            denumire='CAPC A1 SRL', cif='77777771', platitor_tva=platitor, reg_com='J02/1840/2017',
            adresa='str. Emil Montia (Montea) no. 29', oras='Arad', judet='RO-AR', telefon='0724536711',
            email='capcaunu@gmail.com', capital_social='200')
        client = Client.objects.create(
            firma=firma, denumire='PORKPROD SRL', cif='18595092', reg_com='J2006000721024',
            adresa='sat Iratoșu, comuna Iratoșu FN, SAT IRATOSU COM. IRATOSU', oras='Iratoșu',
            judet='RO-AR', email='office@porkprod.ro', telefon='0743843628')
        serie = SerieFactura.objects.create(firma=firma, serie='CAP', urmatorul_numar=621)
        f = Factura.objects.create(firma=firma, client=client, serie=serie,
                                   data_emitere=datetime.date(2026, 8, 18))
        LinieFactura.objects.create(
            factura=f, denumire='Presări de servicii conform contract CAP26021701 din 17-02-2026',
            cantitate=Decimal('1'), pret_unitar=Decimal('9000'), cota_tva=Decimal('21' if platitor else '0'))
        f.emite()
        f.id_incarcare = '6696319724'
        open(iesire, 'wb').write(pdf.construieste_pdf(f))
        raise _Rollback
except _Rollback:
    pass
