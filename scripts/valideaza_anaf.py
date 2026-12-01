import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
"""Generează un UBL de probă (vânzător neplătitor + plătitor) și îl validează prin serviciul
public ANAF (validare/FACT1). Rulează în tranzacție anulată — nu scrie nimic în DB.

    python manage.py runscript-style: DJANGO_SETTINGS_MODULE=config.settings python scripts/valideaza_anaf.py
"""
import json
from decimal import Decimal

import requests
from django.db import transaction

from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.facturare.services import ubl
from apps.firme.models import Firma


class _Rollback(Exception):
    pass


def proba(platitor, cota):
    f = Firma.objects.create(
        denumire='CAPC A1' if not platitor else 'Demo SRL', cif='38348496' if not platitor else '99999992',
        platitor_tva=platitor, reg_com='ROONC.J2/1840/2017' if not platitor else 'J2/1/2020',
        adresa='str. Emil Montia nr. 29', oras='Arad', judet='RO-AR', iban='RO49AAAA1B31007593840000')
    c = Client.objects.create(firma=f, denumire='PORKPROD SRL', cif='18595092', reg_com='J2006000721024',
                              adresa='FN', oras='Iratosu', judet='RO-AR')
    s = SerieFactura.objects.create(firma=f, serie='TST')
    fa = Factura.objects.create(firma=f, client=c, serie=s)
    LinieFactura.objects.create(factura=fa, denumire='Servicii', pret_unitar=Decimal('100'),
                                cota_tva=Decimal(cota))
    fa.emite()
    xml = ubl.construieste_xml(fa)
    r = requests.post('https://webservicesp.anaf.ro/prod/FCTEL/rest/validare/FACT1', data=xml,
                      headers={'Content-Type': 'text/plain'}, timeout=40)
    try:
        d = r.json()
        print('platitor' if platitor else 'neplatitor', '->', d.get('stare'),
              [m['message'].split('textEroare=')[-1][:160] for m in d.get('Messages', [])])
    except ValueError:
        print('răspuns:', r.status_code, r.text[:300])


try:
    with transaction.atomic():
        proba(False, 0)
        proba(True, 21)
        raise _Rollback
except _Rollback:
    pass
