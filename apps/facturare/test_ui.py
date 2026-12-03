"""Fum: fiecare pagină se randează (200) cu date reale, prin Inertia.js."""
import datetime as dt
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase

from apps.dosar.models import DocumentContabil, Recurenta
from apps.efactura.models import DocumentSPV
from apps.firme.models import AccesFirma, Firma
from apps.firme.test_helpers import inertia_page

from .models import Client, Factura, LinieFactura, SerieFactura


class InterfataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user('ui', password='p', first_name='Dan')
        cls.firma = Firma.objects.create(
            denumire='UI SRL',
            cif='12121212',
            platitor_tva=False,
            adresa='Str 1',
            oras='Arad',
            judet='RO-AR',
        )
        AccesFirma.objects.create(user=cls.user, firma=cls.firma)
        c = Client.objects.create(
            firma=cls.firma, denumire='Client SA', cif='87654321', adresa='S', oras='Cluj', judet='RO-CJ'
        )
        s = SerieFactura.objects.create(firma=cls.firma, serie='UI')
        cls.f = Factura.objects.create(firma=cls.firma, client=c, serie=s, data_emitere=dt.date.today())
        LinieFactura.objects.create(
            factura=cls.f, denumire='Servicii', pret_unitar=Decimal('100'), cota_tva=Decimal('0')
        )
        cls.f.emite()
        cls.doc = DocumentSPV.objects.create(
            firma=cls.firma,
            id_anaf='9',
            tip='FACTURA PRIMITA',
            stare='parsat',
            furnizor_nume='Digi',
            numar_factura='D1',
            data_emitere=dt.date.today(),
            valoare_totala=Decimal('10'),
            moneda='RON',
        )
        DocumentContabil.objects.create(
            firma=cls.firma,
            luna=dt.date.today().replace(day=1),
            tip='extras',
            fisier=ContentFile(b'x', name='e.csv'),
            nume_original='e.csv',
        )
        Recurenta.objects.create(firma=cls.firma, partener='Digi')

    def setUp(self):
        self.client.login(username='ui', password='p')

    def test_toate_paginile_se_randeaza(self):
        pagini = [
            ('/', 'Facturare/Dashboard'),
            ('/facturi/', 'Facturare/Facturi'),
            ('/facturi/?stare=ok', 'Facturare/Facturi'),
            ('/facturi/noua/', 'Facturare/FacturaForm'),
            (f'/facturi/{self.f.pk}/', 'Facturare/FacturaDetaliu'),
            ('/clienti/', 'Facturare/Clienti'),
            ('/clienti/nou/', 'Facturare/ClientForm'),
            ('/contracte/', 'Contracte/Lista'),
            ('/contracte/nou/', 'Contracte/Form'),
            ('/anaf/', 'Efactura/Conectare'),
            ('/anaf/documente/', 'Efactura/Documente'),
            ('/anaf/spv/', 'Efactura/SpvFiscal'),
            ('/anaf/documente/?dir=trimise', 'Efactura/Documente'),
            (f'/anaf/documente/{self.doc.pk}/', 'Efactura/DocumentDetaliu'),
            ('/dosar/', 'Dosar/Dosar'),
            ('/dosar/recurente/', 'Dosar/Recurente'),
            ('/dosar/arhiva/', 'Dosar/Arhiva'),
            ('/dosar/documente/', 'Dosar/Documente'),
            ('/banca/', 'Banca/Acasa'),
            ('/banca/tranzactii/', 'Banca/Tranzactii'),
            ('/banca/reguli/', 'Banca/Reguli'),
            ('/banca/extrase-pdf/', 'Banca/ExtrasePdf'),
            ('/persoane/', 'Persoane/Lista'),
            ('/contabilitate/plan/', 'Contabilitate/PlanConturi'),
            ('/contabilitate/solduri-initiale/', 'Contabilitate/SolduriInitiale'),
            ('/contabilitate/note/', 'Contabilitate/NoteContabile'),
            ('/contabilitate/note/noua/', 'Contabilitate/NotaForm'),
            ('/contabilitate/fisa/5121/', 'Contabilitate/FisaCont'),
            ('/contabilitate/inchidere/', 'Contabilitate/InchidereLuna'),
            ('/contabilitate/balanta/', 'Contabilitate/Balanta'),
            ('/firme/alege/', 'Firme/Alege'),
        ]
        for url, expected_component in pagini:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            page = inertia_page(r)
            self.assertEqual(page['component'], expected_component, url)

    def test_bara_laterala_si_firma_activa(self):
        r = self.client.get('/')
        page = inertia_page(r)
        self.assertEqual(page['component'], 'Facturare/Dashboard')
        self.assertEqual(page['props']['firma']['denumire'], 'UI SRL')
        self.assertIn('navCounts', page['props'])
        self.assertEqual(page['props']['auth']['user']['username'], 'ui')

    def test_login_fara_bara_laterala(self):
        self.client.logout()
        r = self.client.get('/login/')
        self.assertEqual(r.status_code, 200)
        page = inertia_page(r)
        self.assertEqual(page['component'], 'Auth/Login')
        self.assertIsNone(page['props']['auth']['user'])
        self.assertIsNone(page['props']['firma'])

    def test_inertia_json_post_login_client_si_factura(self):
        import json

        self.client.logout()
        r = self.client.post(
            '/login/',
            data=json.dumps({'username': 'ui', 'password': 'p', 'next': ''}),
            content_type='application/json',
            HTTP_X_INERTIA='true',
        )
        self.assertEqual(r.status_code, 302)

        r = self.client.post(
            '/clienti/nou/',
            data=json.dumps({
                'tip': 'juridica',
                'denumire': 'Inertia Client SRL',
                'cif': '11223344',
                'platitor_tva': False,
                'reg_com': '',
                'adresa': 'Str 2',
                'oras': 'Arad',
                'judet': 'RO-AR',
                'tara': 'RO',
                'email': '',
                'telefon': '',
            }),
            content_type='application/json',
            HTTP_X_INERTIA='true',
        )
        self.assertEqual(r.status_code, 302)
        c = Client.objects.get(denumire='Inertia Client SRL')
        serie = SerieFactura.objects.get(firma=self.firma)

        r = self.client.post(
            '/facturi/noua/',
            data=json.dumps({
                'tip': '380',
                'client': str(c.pk),
                'serie': str(serie.pk),
                'data_emitere': dt.date.today().isoformat(),
                'data_scadenta': '',
                'moneda': 'RON',
                'factura_origine': '',
                'observatii': 'Test Inertia',
                'action': 'emite',
                'linii': [
                    {
                        'id': None,
                        'denumire': 'Consultanță',
                        'um': 'H87',
                        'cantitate': '2',
                        'pret_unitar': '150',
                        'cota_tva': '0',
                        'DELETE': False,
                    }
                ],
            }),
            content_type='application/json',
            HTTP_X_INERTIA='true',
        )
        self.assertEqual(r.status_code, 302)
        f = Factura.objects.filter(client=c).get()
        self.assertTrue(f.emisa)
        self.assertEqual(f.total, Decimal('300.00'))
