"""Randează paginile principale (date de probă, tranzacție anulată) în fișiere HTML autonome (CSS inline).

    python scripts/randeaza_pagini.py <folder_iesire>
"""
import datetime as dt
import os
import sys
from decimal import Decimal

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.core.files.base import ContentFile  # noqa: E402
from django.db import transaction  # noqa: E402
from django.test import Client as HttpClient  # noqa: E402

from apps.banca.models import ContBancar, ImportExtras, TranzactieBancara  # noqa: E402
from apps.banca.services import potrivire as pot  # noqa: E402
from apps.dosar.models import DocumentContabil, Recurenta  # noqa: E402
from apps.efactura.models import DocumentSPV  # noqa: E402
from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura  # noqa: E402
from apps.firme.models import AccesFirma, Firma  # noqa: E402

PAGINI = {'banca': '/banca/', 'tranzactii': '/banca/tranzactii/', 'mapare': None, 'panou': '/', 'facturi': '/facturi/', 'factura_noua': '/facturi/noua/', 'dosar': '/dosar/',
          'documente': '/anaf/documente/', 'clienti': '/clienti/nou/'}


class _Rollback(Exception):
    pass


iesire = sys.argv[1]
os.makedirs(iesire, exist_ok=True)
css = open(os.path.join(settings.BASE_DIR, 'static', 'css', 'app.css'), encoding='utf-8').read()
settings.ALLOWED_HOSTS = ['testserver']
try:
    with transaction.atomic():
        u = get_user_model().objects.create_user('previzualizare_ui', password=os.urandom(8).hex(), first_name='Dan')
        firma = Firma.objects.create(denumire='CAPC A1 SRL', cif='77777770', platitor_tva=False, adresa='Str. 1',
                                     oras='Arad', judet='RO-AR', mediu_anaf='test')
        AccesFirma.objects.create(user=u, firma=firma)
        c = Client.objects.create(firma=firma, denumire='PORKPROD SRL', cif='18595092', adresa='FN', oras='Iratoșu', judet='RO-AR')
        s = SerieFactura.objects.create(firma=firma, serie='CAP', urmatorul_numar=622)
        f = Factura.objects.create(firma=firma, client=c, serie=s, data_emitere=dt.date.today())
        LinieFactura.objects.create(factura=f, denumire='Servicii prestate conform contract', pret_unitar=Decimal('30000'),
                                    cota_tva=Decimal('0'))
        f.emite()
        for i, (nume, nr, suma) in enumerate([('Digi Romania S.A.', 'FDB26 72804798', '170.14'),
                                              ('Doba Livia — expert contabil', 'DLEC 0152', '500.00')]):
            DocumentSPV.objects.create(firma=firma, id_anaf=str(100 + i), tip='FACTURA PRIMITA', stare='parsat',
                                       furnizor_nume=nume, numar_factura=nr, data_emitere=dt.date.today(),
                                       valoare_totala=Decimal(suma), moneda='RON',
                                       data_creare=dt.datetime.now(dt.timezone.utc))
        Recurenta.objects.create(firma=firma, partener='Doba Livia', descriere='Contabil, lunar')
        DocumentContabil.objects.create(firma=firma, luna=dt.date.today().replace(day=1), tip='chitanta',
                                        fisier=ContentFile(b'x', name='bon.pdf'), nume_original='bon.pdf', partener='Shop')
        cr = ContBancar.objects.create(firma=firma, banca='revolut', iban='RO28BTRLRONCRT0CW5866701', moneda='RON', denumire='Cont curent')
        ci = ContBancar.objects.create(firma=firma, banca='ing', iban='RO51INGB0001000000018827', moneda='RON')
        imp = ImportExtras.objects.create(firma=firma, cont=ci, nume_original='extras_octombrie.xlsx', hash_fisier='h', stare='importat', nr_noi=3)
        zi = dt.date.today()
        for i, (cont, suma, desc, contra, iban) in enumerate([
                (ci, '-170.14', 'Plata DIGI FDB26 72804798', 'DIGI ROMANIA SA', 'RO51INGB0001000000018827'),
                (cr, '-500.00', 'Doba Livia DLEC 0152', 'DOBA LIVIA', 'RO28BTRLRONCRT0CW5866701'),
                (ci, '-12.00', 'Comision administrare cont', '', ''),
                (cr, '30000.00', 'Incasare PORKPROD CAP0622', 'PORKPROD SRL', '')]):
            TranzactieBancara.objects.create(firma=firma, cont=cont, import_extras=imp, data=zi - dt.timedelta(days=i), suma=Decimal(suma),
                                             descriere=desc, contrapartida=contra, iban_contrapartida=iban, sold=Decimal('1000.00'),
                                             cheie_dedup=f'k{i}')
        DocumentSPV.objects.create(firma=firma, id_anaf='doba1', tip='FACTURA PRIMITA', stare='parsat', furnizor_nume='DOBA LIVIA -EXPERT CONTABIL',
                                   numar_factura='DLEC 0147', data_emitere=dt.date.today() - dt.timedelta(days=30), valoare_totala=Decimal('4000.00'),
                                   moneda='RON', iban_furnizor='RO28BTRLRONCRT0CW5866701', furnizor_cif='15458395')
        DocumentSPV.objects.filter(numar_factura='DLEC 0152').update(iban_furnizor='RO28BTRLRONCRT0CW5866701', furnizor_cif='15458395')
        tdoba = TranzactieBancara.objects.create(firma=firma, cont=cr, import_extras=imp, data=zi, suma=Decimal('-4500.00'),
                                                 descriere='Plata facturi la zi servicii contabilitate', contrapartida='DOBA LIVIA -EXPERT CONTABIL',
                                                 iban_contrapartida='RO28BTRLRONCRT0CW5866701', cheie_dedup='doba')
        pot.propune(TranzactieBancara.objects.filter(firma=firma))
        http = HttpClient()
        http.force_login(u)
        PAGINI['mapare'] = f'/banca/import/{imp.pk}/'
        PAGINI['alocare'] = f'/banca/tranzactii/{tdoba.pk}/'
        for nume, url in PAGINI.items():
            r = http.get(url)
            html = r.content.decode('utf-8')
            html = html.replace('<link rel="stylesheet" href="/static/css/app.css">', f'<style>{css}</style>')
            open(os.path.join(iesire, f'{nume}.html'), 'w', encoding='utf-8').write(html)
            print(nume, r.status_code, len(html))
        raise _Rollback
except _Rollback:
    pass
