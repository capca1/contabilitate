from datetime import date as dt_date, timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone
from lxml import etree

from apps.efactura.models import AnafOAuthApp, AnafToken, AnafTokenFirma
from apps.efactura.services import fctel_client
from apps.firme.models import AccesFirma, Firma

from .models import Client, Factura, LinieFactura, SerieFactura
from .services import trimitere, ubl, verificare

NS = {'cbc': ubl.NS_CBC, 'cac': ubl.NS_CAC}


def make_firma(platitor=True, cif='12345678'):
    return Firma.objects.create(
        denumire='Test SRL', cif=cif, platitor_tva=platitor, reg_com='J40/1/2020',
        adresa='Str. Test 1', oras='SECTOR1', judet='RO-B', iban='RO49AAAA1B31007593840000')


def make_factura(firma, tip='juridica', cota=21):
    client = Client.objects.create(
        firma=firma, tip=tip, denumire='Client SA', cif='87654321' if tip == 'juridica' else '',
        adresa='Str. C 2', oras='Cluj-Napoca', judet='RO-CJ')
    serie = SerieFactura.objects.create(firma=firma, serie='TST', implicita=True)
    f = Factura.objects.create(firma=firma, client=client, serie=serie)
    LinieFactura.objects.create(factura=f, denumire='Serviciu', cantitate=Decimal('3'),
                                pret_unitar=Decimal('33.3333'), cota_tva=Decimal(cota))
    LinieFactura.objects.create(factura=f, denumire='Produs', cantitate=Decimal('2.5'),
                                pret_unitar=Decimal('10'), cota_tva=Decimal(cota))
    f.emite()
    return f


class CalculTests(TestCase):
    def test_totaluri_si_numerotare(self):
        f = make_factura(make_firma())
        self.assertEqual(f.numar, 1)
        self.assertEqual(f.numar_complet, 'TST0001')
        # 3*33.3333=100.00 ; 2.5*10=25.00 -> baza 125.00, TVA 26.25
        self.assertEqual(f.total_fara_tva, Decimal('125.00'))
        self.assertEqual(f.total_tva, Decimal('26.25'))
        self.assertEqual(f.total, Decimal('151.25'))

    def test_numar_urmator_fara_goluri(self):
        firma = make_firma()
        f1 = make_factura(firma)
        f2 = Factura.objects.create(firma=firma, client=f1.client, serie=f1.serie)
        LinieFactura.objects.create(factura=f2, denumire='x', pret_unitar=Decimal('1'))
        f2.emite()
        self.assertEqual(f2.numar, 2)

    def test_fara_linii_nu_se_emite(self):
        firma = make_firma()
        f1 = make_factura(firma)
        f = Factura.objects.create(firma=firma, client=f1.client, serie=f1.serie)
        with self.assertRaises(ValueError):
            f.emite()


class UblTests(TestCase):
    def test_structura_ubl(self):
        f = make_factura(make_firma())
        root = etree.fromstring(ubl.construieste_xml(f))
        self.assertEqual(root.findtext('cbc:ID', namespaces=NS), 'TST0001')
        self.assertEqual(root.findtext('cbc:InvoiceTypeCode', namespaces=NS), '380')
        self.assertEqual(root.findtext('cac:LegalMonetaryTotal/cbc:PayableAmount', namespaces=NS), '151.25')
        self.assertEqual(
            root.findtext('cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID', namespaces=NS),
            'RO12345678')
        self.assertEqual(len(root.findall('cac:InvoiceLine', NS)), 2)

    def test_neplatitor_tva_categoria_O(self):
        f = make_factura(make_firma(platitor=False, cif='11111111'), cota=0)
        root = etree.fromstring(ubl.construieste_xml(f))
        self.assertIsNone(root.find('cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme', NS))
        self.assertEqual(root.findtext('cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID', namespaces=NS), 'O')

    def test_neplatitor_cu_tva_refuzat(self):
        f = make_factura(make_firma(platitor=False, cif='22222222'), cota=21)
        with self.assertRaises(ubl.EroareUBL):
            ubl.construieste_xml(f)

    def test_ciorna_nu_genereaza_xml(self):
        firma = make_firma()
        f = make_factura(firma)
        f.emisa = False
        with self.assertRaises(ubl.EroareUBL):
            ubl.construieste_xml(f)


class TrimitereTests(TestCase):
    def setUp(self):
        self.firma = make_firma()
        self.f = make_factura(self.firma)
        app = AnafOAuthApp.objects.create(nume='T', mediu='test', client_id='x', client_secret='s',
                                          redirect_uri='https://x/cb')
        self.token = AnafToken.objects.create(
            oauth_app=app, serial_certificat='AB', access_token='a', refresh_token='r',
            access_expira_la=timezone.now() + timedelta(days=30),
            refresh_expira_la=timezone.now() + timedelta(days=300))
        AnafTokenFirma.objects.create(token=self.token, firma=self.firma)

    def _resp(self, status, content):
        r = mock.Mock()
        r.status_code, r.content, r.text = status, content, content.decode()
        return r

    def test_fara_token_nu_trimite(self):
        AnafTokenFirma.objects.all().delete()
        ok, msg = trimitere.trimite(self.f)
        self.assertFalse(ok)
        self.assertIn('token', msg.lower())

    def test_upload_ok_apoi_stare_ok(self):
        up = b'<header xmlns="mfp:anaf:dgti:spv:respUploadFisier:v1" ExecutionStatus="0" index_incarcare="555"/>'
        with mock.patch.object(fctel_client.requests, 'post', return_value=self._resp(200, up)):
            ok, _ = trimitere.trimite(self.f)
        self.assertTrue(ok)
        self.f.refresh_from_db()
        self.assertEqual((self.f.stare_anaf, self.f.id_incarcare), ('in_prelucrare', '555'))

        stare = b'<header xmlns="mfp:anaf:dgti:efactura:stareMesajFactura:v1" stare="ok" id_descarcare="999"/>'
        zipr = self._resp(200, b'PK\x03\x04zipdata')
        with mock.patch.object(fctel_client.requests, 'get', side_effect=[self._resp(200, stare), zipr]):
            ok, _ = trimitere.verifica_stare(self.f)
        self.assertTrue(ok)
        self.f.refresh_from_db()
        self.assertEqual((self.f.stare_anaf, self.f.id_descarcare), ('ok', '999'))
        self.assertTrue(self.f.zip_raspuns)

    def test_upload_respins(self):
        err = (b'<header xmlns="mfp:anaf:dgti:spv:respUploadFisier:v1" ExecutionStatus="1">'
               b'<Errors errorMessage="CIF invalid"/></header>')
        with mock.patch.object(fctel_client.requests, 'post', return_value=self._resp(200, err)):
            ok, msg = trimitere.trimite(self.f)
        self.assertFalse(ok)
        self.assertIn('CIF invalid', msg)
        self.f.refresh_from_db()
        self.assertEqual(self.f.stare_anaf, 'eroare')
        self.assertTrue(self.f.retrimitere_posibila)


class VerificareTests(TestCase):
    def test_mapare_anaf(self):
        body = {'found': [{
            'date_generale': {'cui': 12345678, 'denumire': 'FIRMA SRL', 'nrRegCom': 'J12/34/2010',
                              'statusRO_e_Factura': True},
            'inregistrare_scop_Tva': {'scpTVA': True},
            'stare_inactiv': {'statusInactivi': False},
            'adresa_sediu_social': {'sdenumire_Strada': 'Str. Mare', 'snumar_Strada': '5',
                                    'sdenumire_Localitate': 'Municipiul Cluj-Napoca', 'sdenumire_Judet': 'CLUJ'},
        }]}
        r = mock.Mock(status_code=200)
        r.json.return_value = body
        with mock.patch.object(verificare.requests, 'post', return_value=r):
            res = verificare.cauta('RO 12345678')
        self.assertTrue(res.gasit)
        self.assertEqual(res.date['judet'], 'RO-CJ')
        self.assertEqual(res.date['oras'], 'Cluj-Napoca')
        self.assertEqual(res.date['adresa'], 'Str. Mare, 5')
        self.assertTrue(res.date['platitor_tva'])

    def test_bucuresti_sector(self):
        self.assertEqual(verificare.cod_judet('MUNICIPIUL BUCUREŞTI'), 'RO-B')
        self.assertEqual(verificare._localitate('Sector 3 Mun. Bucureşti', 'MUNICIPIUL BUCUREŞTI'), 'SECTOR3')

    def test_rutare_vies(self):
        r = mock.Mock(status_code=200)
        r.json.return_value = {'valid': True, 'name': 'ACME GmbH', 'address': 'Berlin\n10115'}
        with mock.patch.object(verificare.requests, 'post', return_value=r) as p:
            res = verificare.cauta('DE123456789')
        self.assertEqual(p.call_args.kwargs['json'], {'countryCode': 'DE', 'vatNumber': '123456789'})
        self.assertEqual(res.date['tara'], 'DE')

    def test_anaf_indisponibil_nu_arunca(self):
        with mock.patch.object(verificare.requests, 'post', side_effect=verificare.requests.ConnectionError('x')):
            res = verificare.cauta('12345678')
        self.assertFalse(res.ok)
        self.assertIn('indisponibil', res.eroare)


class IzolareTenantTests(TestCase):
    def test_utilizatorul_nu_vede_factura_altei_firme(self):
        u = get_user_model().objects.create_user('u', password='p')
        a, b = make_firma(cif='10000001'), make_firma(cif='10000002')
        AccesFirma.objects.create(user=u, firma=a)
        fb = make_factura(b)
        self.client.login(username='u', password='p')
        self.assertEqual(self.client.get(f'/facturi/{fb.pk}/').status_code, 404)
        self.assertEqual(self.client.get('/facturi/').status_code, 200)


class FormNeplatitorTests(TestCase):
    def test_formular_ofera_doar_tva_zero(self):
        from apps.firme.test_helpers import inertia_page

        u = get_user_model().objects.create_user('np', password='p')
        firma = make_firma(platitor=False, cif='33333333')
        AccesFirma.objects.create(user=u, firma=firma)
        self.client.login(username='np', password='p')
        r = self.client.get('/facturi/noua/')
        self.assertEqual(r.status_code, 200)
        cote = inertia_page(r)['props']['choices']['cote']
        self.assertEqual(cote, [['0', '0%']])


class PdfTests(TestCase):
    def _text(self, pdf_bytes):
        import re
        import zlib
        return pdf_bytes  # conținut comprimat: verificăm doar structura

    def test_pdf_generat_la_emitere_si_stocat(self):
        f = make_factura(make_firma())
        self.assertTrue(f.pdf_fisier)
        continut = f.pdf_fisier.read()
        self.assertTrue(continut.startswith(b'%PDF'))
        self.assertGreater(len(continut), 2000)

    def test_pdf_platitor_si_neplatitor(self):
        from .services import pdf
        for platitor, cota in ((True, 21), (False, 0)):
            f = make_factura(make_firma(platitor=platitor, cif='4444444%d' % platitor), cota=cota)
            self.assertTrue(pdf.construieste_pdf(f).startswith(b'%PDF'))

    def test_endpoint_pdf(self):
        u = get_user_model().objects.create_user('pdfu', password='p')
        firma = make_firma(cif='55555555')
        AccesFirma.objects.create(user=u, firma=firma)
        f = make_factura(firma)
        self.client.login(username='pdfu', password='p')
        r = self.client.get(f'/facturi/{f.pk}/pdf/')
        self.assertEqual((r.status_code, r['Content-Type']), (200, 'application/pdf'))


class DocumenteSPVTests(TestCase):
    """Sincronizare facturi primite: listă + descărcare ZIP + parsare (ANAF simulat)."""

    def setUp(self):
        self.firma = make_firma(cif='66666666')
        app = AnafOAuthApp.objects.create(nume='T', mediu='test', client_id='x', client_secret='s',
                                          redirect_uri='https://x/cb')
        token = AnafToken.objects.create(
            oauth_app=app, serial_certificat='ZZ', access_token='a', refresh_token='r',
            access_expira_la=timezone.now() + timedelta(days=30),
            refresh_expira_la=timezone.now() + timedelta(days=300))
        AnafTokenFirma.objects.create(token=token, firma=self.firma)

    @staticmethod
    def _zip_factura():
        import io
        import zipfile
        f = make_factura(make_firma(cif='77777777'), cota=21)
        xml = ubl.construieste_xml(f)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('123.xml', xml)
            z.writestr('semnatura_123.xml', b'<sig/>')
        return buf.getvalue()

    def test_sincronizare_si_descarcare(self):
        from apps.efactura.models import DocumentSPV
        from apps.efactura.services import spv_sync
        lista = mock.Mock(status_code=200)
        lista.json.return_value = {'mesaje': [{
            'id': '4001', 'id_solicitare': '9', 'tip': 'FACTURA PRIMITA', 'data_creare': '202610101200',
            'detalii': 'cif_emitent=87654321 cif_beneficiar=66666666'}]}
        zipr = mock.Mock(status_code=200, content=self._zip_factura())
        zipr.headers = {}
        with mock.patch.object(fctel_client.requests, 'get', side_effect=[lista, lista, zipr]) as g:
            r = spv_sync.sincronizeaza(self.firma)
            d = spv_sync.descarca_urmatoarele(self.firma)
        self.assertTrue(r['ok'])
        self.assertIn('/prod/', g.call_args_list[0].args[0])          # facturile reale = mediul prod
        doc = DocumentSPV.objects.get(id_anaf='4001')
        self.assertEqual((d['ok'], d['ramase']), (1, 0))
        self.assertEqual(doc.stare, 'parsat')
        self.assertEqual(doc.numar_factura, 'TST0001')
        self.assertEqual(doc.valoare_totala, Decimal('151.25'))
        self.assertEqual(doc.cif_emitent, '87654321')
        # idempotent: a doua listare nu dublează
        with mock.patch.object(fctel_client.requests, 'get', side_effect=[lista, lista]):
            r2 = spv_sync.sincronizeaza(self.firma)
        self.assertEqual(DocumentSPV.objects.count(), 1)
        self.assertEqual(r2['noi'], 0)


class NumerotareTests(TestCase):
    def test_format_anaf_si_afisare_pdf(self):
        firma = make_firma(cif='88888888')
        f = make_factura(firma)
        f.serie.urmatorul_numar = 622
        self.assertEqual(f.numar_complet, 'TST0001')       # ca în ANAF
        self.assertEqual(f.numar_afisat, 'TST 0001')       # ca pe modelul PDF
        self.assertEqual(f.cod_fisier, 'TST0001')


class FaraEmailEmitentTests(TestCase):
    def test_emailul_emitentului_nu_apare_in_xml(self):
        firma = make_firma(cif='91919191')
        firma.email = 'secret@emitent.ro'
        firma.save()
        f = make_factura(firma)
        self.assertNotIn(b'secret@emitent.ro', ubl.construieste_xml(f))
        self.assertNotIn(b'ElectronicMail', ubl.construieste_xml(f))


class DatePlataTests(TestCase):
    """Datele de plată din factura primită: parsare, salvare, afișare, marcare plătită."""

    def setUp(self):
        from apps.efactura.models import DocumentSPV
        from apps.efactura.services import spv_sync
        self.firma = make_firma(cif='55556666')
        self.u = get_user_model().objects.create_user('pl', password='p')
        AccesFirma.objects.create(user=self.u, firma=self.firma)
        emitent = make_firma(cif='77778888')            # are IBAN în datele de test
        fa = make_factura(emitent, cota=21)
        fa.data_scadenta = dt_date(2026, 10, 30)
        fa.save()
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('1.xml', ubl.construieste_xml(fa))
        self.doc = DocumentSPV.objects.create(firma=self.firma, id_anaf='7001', tip='FACTURA PRIMITA', stare='nou')
        self.doc.zip_arhiva.save('7001.zip', ContentFile(buf.getvalue()), save=False)
        from apps.efactura.services import ubl_parser
        xml = ubl_parser.extrage_xml_din_zip(buf.getvalue())
        for k, v in ubl_parser.parseaza_factura(xml).items():
            if k != 'e_credit_note':
                setattr(self.doc, k, v)
        spv_sync.aplica_plata(self.doc, xml)
        self.doc.stare = 'parsat'
        self.doc.save()
        self.client.login(username='pl', password='p')

    def test_campuri_de_plata_salvate(self):
        self.assertEqual(self.doc.iban_furnizor, 'RO49AAAA1B31007593840000')
        self.assertEqual(self.doc.mod_plata, 'Plată în cont bancar')
        self.assertEqual(self.doc.data_scadenta, dt_date(2026, 10, 30))

    def test_pagina_documentului_arata_datele_de_plata(self):
        from apps.firme.test_helpers import inertia_page

        r = self.client.get(f'/anaf/documente/{self.doc.pk}/')
        props = inertia_page(r)['props']
        self.assertEqual(props['det']['plata']['conturi'][0]['iban'], 'RO49AAAA1B31007593840000')
        self.assertEqual(props['det']['plata']['scadenta'], '2026-10-30')

    def test_marcare_platita_si_anulare(self):
        self.client.post(f'/anaf/documente/{self.doc.pk}/plata/', {'data': '2026-10-20'})
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.platita_la, dt_date(2026, 10, 20))
        self.assertEqual(self.doc.stare_plata[0], 'ok')
        self.client.post(f'/anaf/documente/{self.doc.pk}/plata/', {'anuleaza': '1'})
        self.doc.refresh_from_db()
        self.assertIsNone(self.doc.platita_la)

    def test_fila_de_platit(self):
        r = self.client.get('/anaf/documente/?dir=de_platit')
        self.assertContains(r, 'RO49AAAA1B31007593840000')
        self.client.post(f'/anaf/documente/{self.doc.pk}/plata/', {'data': '2026-10-20'})
        self.assertNotContains(self.client.get('/anaf/documente/?dir=de_platit'), 'RO49AAAA1B31007593840000')

    def test_izolare_intre_firme(self):
        alt = get_user_model().objects.create_user('alt', password='p')
        AccesFirma.objects.create(user=alt, firma=make_firma(cif='99990000'))
        self.client.login(username='alt', password='p')
        self.assertEqual(self.client.post(f'/anaf/documente/{self.doc.pk}/plata/', {}).status_code, 404)
