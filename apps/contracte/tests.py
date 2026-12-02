import datetime as dt
import json
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.facturare.models import Client, Factura, SerieFactura
from apps.firme.models import AccesFirma, Firma
from apps.firme.test_helpers import inertia_page

from .models import ActAditional, Contract, LinieContract
from .services import alerte_contracte, calculeaza_urmatoarea_data, genereaza_factura


class ContracteServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.firma_tva = Firma.objects.create(
            denumire='Consultanță TVA SRL',
            cif='12345678',
            platitor_tva=True,
            adresa='Str. Exemplu 1',
            oras='Arad',
            judet='RO-AR',
        )
        cls.firma_neplat = Firma.objects.create(
            denumire='Micro Neplatitor SRL',
            cif='87654321',
            platitor_tva=False,
            adresa='Str. B 2',
            oras='Arad',
            judet='RO-AR',
        )
        cls.client_obj = Client.objects.create(
            firma=cls.firma_tva,
            denumire='Client Alfa SA',
            cif='22334455',
            adresa='Str. C 3',
            oras='Cluj',
            judet='RO-CJ',
        )
        cls.client_neplat = Client.objects.create(
            firma=cls.firma_neplat,
            denumire='Client Beta SRL',
            cif='33445566',
            adresa='Str. D 4',
            oras='Timișoara',
            judet='RO-TM',
        )
        cls.serie_tva = SerieFactura.objects.create(firma=cls.firma_tva, serie='CT', implicita=True)
        cls.serie_neplat = SerieFactura.objects.create(firma=cls.firma_neplat, serie='MN', implicita=True)

    def test_calculeaza_urmatoarea_data_clamp_sfarsit_luna(self):
        # 31 ianuarie + 1 lună cu zi=31 -> 28/29 februarie
        nxt = calculeaza_urmatoarea_data(dt.date(2026, 1, 31), 'lunar', zi=31)
        self.assertEqual(nxt, dt.date(2026, 2, 28))

        nxt_q = calculeaza_urmatoarea_data(dt.date(2026, 1, 15), 'trimestrial', zi=15)
        self.assertEqual(nxt_q, dt.date(2026, 4, 15))

        nxt_y = calculeaza_urmatoarea_data(dt.date(2024, 2, 29), 'anual', zi=29)
        self.assertEqual(nxt_y, dt.date(2025, 2, 28))

        self.assertIsNone(calculeaza_urmatoarea_data(dt.date(2026, 1, 1), 'unic', zi=1))

    def test_genereaza_factura_din_linii_si_avanseaza_recurenta(self):
        c = Contract.objects.create(
            firma=self.firma_tva,
            directie='client',
            numar='CTR-01/2026',
            data_incheiere=dt.date(2026, 1, 10),
            client=self.client_obj,
            obiect='Mentenanță aplicație',
            periodicitate='lunar',
            zi_facturare=10,
            termen_plata_zile=14,
            urmatoarea_facturare=dt.date(2026, 3, 10),
        )
        LinieContract.objects.create(
            contract=c,
            denumire='Abonament lunar',
            um='MON',
            cantitate=Decimal('2'),
            pret_unitar=Decimal('500'),
            cota_tva=Decimal('21'),
        )

        # Generare ciornă
        f_ciorna = genereaza_factura(c, data_emitere=dt.date(2026, 3, 10), emite_direct=False)
        self.assertFalse(f_ciorna.emisa)
        self.assertEqual(f_ciorna.contract_id, c.pk)
        self.assertEqual(f_ciorna.data_scadenta, dt.date(2026, 3, 24))
        calc = f_ciorna.calculeaza()
        self.assertEqual(calc['fara_tva'], Decimal('1000.00'))
        self.assertEqual(calc['tva'], Decimal('210.00'))
        self.assertEqual(calc['total'], Decimal('1210.00'))

        c.refresh_from_db()
        self.assertEqual(c.ultima_facturare, dt.date(2026, 3, 10))
        self.assertEqual(c.urmatoarea_facturare, dt.date(2026, 4, 10))

        # Generare cu emitere directă
        f_emisa = genereaza_factura(c, data_emitere=dt.date(2026, 4, 10), emite_direct=True)
        self.assertTrue(f_emisa.emisa)
        self.assertEqual(f_emisa.numar_complet, 'CT0001')

    def test_genereaza_factura_fallback_valoare_fara_tva_pentru_neplatitor(self):
        c = Contract.objects.create(
            firma=self.firma_neplat,
            directie='client',
            numar='CTR-NEPLAT',
            data_incheiere=dt.date(2026, 2, 1),
            client=self.client_neplat,
            obiect='Consultanță lunară',
            valoare=Decimal('1500.00'),
            periodicitate='unic',
        )
        f = genereaza_factura(c, data_emitere=dt.date(2026, 2, 5), emite_direct=True)
        self.assertTrue(f.emisa)
        self.assertEqual(f.total, Decimal('1500.00'))
        self.assertEqual(f.linii.get().cota_tva, Decimal('0'))

    def test_alerte_contracte_si_blocaj_furnizor(self):
        azi = dt.date(2026, 6, 1)
        c_exp = Contract.objects.create(
            firma=self.firma_tva,
            directie='furnizor',
            numar='FURN-01',
            data_incheiere=dt.date(2025, 6, 15),
            data_sfarsit=dt.date(2026, 6, 15),
            zile_preaviz=30,
            partener_nume='Furnizor Net SA',
            obiect='Internet sediu',
            stare='activ',
        )
        c_fact = Contract.objects.create(
            firma=self.firma_tva,
            directie='client',
            numar='CLI-DUE',
            data_incheiere=dt.date(2026, 1, 1),
            client=self.client_obj,
            obiect='Hosting',
            valoare=Decimal('200'),
            periodicitate='lunar',
            urmatoarea_facturare=dt.date(2026, 6, 1),
            stare='activ',
        )
        # Contract suspendat nu apare în alerte
        Contract.objects.create(
            firma=self.firma_tva,
            directie='client',
            numar='CLI-SUSP',
            data_incheiere=dt.date(2025, 1, 1),
            data_sfarsit=dt.date(2026, 6, 5),
            client=self.client_obj,
            obiect='Suspendat',
            periodicitate='lunar',
            urmatoarea_facturare=dt.date(2026, 6, 1),
            stare='suspendat',
        )

        res = alerte_contracte(self.firma_tva, azi=azi)
        self.assertEqual([c.pk for c in res['expira']], [c_exp.pk])
        self.assertEqual([c.pk for c in res['de_facturat']], [c_fact.pk])
        self.assertEqual(res['total'], 2)

        with self.assertRaises(ValueError):
            genereaza_factura(c_exp)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ContracteViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user('ctruser', password='p')
        cls.firma1 = Firma.objects.create(
            denumire='Firma Unu SRL',
            cif='11112222',
            platitor_tva=True,
            adresa='Str 1',
            oras='Arad',
            judet='RO-AR',
        )
        cls.firma2 = Firma.objects.create(
            denumire='Firma Doi SRL',
            cif='33334444',
            platitor_tva=True,
            adresa='Str 2',
            oras='Arad',
            judet='RO-AR',
        )
        AccesFirma.objects.create(user=cls.user, firma=cls.firma1)
        cls.client1 = Client.objects.create(
            firma=cls.firma1,
            denumire='Client Unu SRL',
            cif='55556666',
            adresa='Str C',
            oras='Arad',
            judet='RO-AR',
        )
        cls.serie1 = SerieFactura.objects.create(firma=cls.firma1, serie='F1', implicita=True)
        cls.contract_f2 = Contract.objects.create(
            firma=cls.firma2,
            directie='furnizor',
            numar='SECRET-F2',
            data_incheiere=dt.date(2026, 1, 1),
            partener_nume='Secret SA',
            obiect='Confidențial',
        )

    def setUp(self):
        self.client.force_login(self.user)
        session = self.client.session
        session['firma_id'] = self.firma1.pk
        session.save()

    def test_crud_contract_cu_fisier_si_act_aditional_si_izolare(self):
        # 1. Creare contract cu linii via JSON
        r = self.client.post(
            '/contracte/nou/',
            data=json.dumps({
                'directie': 'client',
                'numar': 'C-100/2026',
                'data_incheiere': '2026-03-01',
                'data_inceput': '2026-03-01',
                'data_sfarsit': '2026-12-31',
                'prelungire_automata': True,
                'zile_preaviz': '30',
                'stare': 'activ',
                'client': str(self.client1.pk),
                'partener_nume': '',
                'partener_cif': '',
                'obiect': 'Suport tehnic',
                'valoare': '1200.00',
                'moneda': 'RON',
                'periodicitate': 'lunar',
                'zi_facturare': '1',
                'termen_plata_zile': '15',
                'urmatoarea_facturare': '',
                'observatii': 'Nota test',
                'linii': [
                    {
                        'id': None,
                        'denumire': 'Ore suport',
                        'um': 'MON',
                        'cantitate': '1',
                        'pret_unitar': '1200',
                        'cota_tva': '21',
                        'DELETE': False,
                    }
                ],
            }),
            content_type='application/json',
            HTTP_X_INERTIA='true',
        )
        self.assertEqual(r.status_code, 302)
        c = Contract.objects.get(firma=self.firma1, numar='C-100/2026')
        self.assertTrue(c.prelungire_automata)
        self.assertEqual(c.linii.count(), 1)
        self.assertIsNotNone(c.urmatoarea_facturare)

        # 2. Editare cu upload PDF via multipart + linii_json
        pdf = SimpleUploadedFile('contract.pdf', b'%PDF-1.4\n%test', content_type='application/pdf')
        r_edit = self.client.post(
            f'/contracte/{c.pk}/edit/',
            data={
                'directie': 'client',
                'numar': 'C-100/2026',
                'data_incheiere': '2026-03-01',
                'data_inceput': '2026-03-01',
                'data_sfarsit': '2026-12-31',
                'prelungire_automata': 'true',
                'zile_preaviz': '30',
                'stare': 'activ',
                'client': str(self.client1.pk),
                'partener_nume': '',
                'partener_cif': '',
                'obiect': 'Suport tehnic extins',
                'valoare': '1200.00',
                'moneda': 'RON',
                'periodicitate': 'lunar',
                'zi_facturare': '1',
                'termen_plata_zile': '15',
                'urmatoarea_facturare': c.urmatoarea_facturare.isoformat(),
                'observatii': '',
                'fisier': pdf,
                'linii_json': json.dumps([
                    {
                        'id': c.linii.get().pk,
                        'denumire': 'Ore suport extins',
                        'um': 'MON',
                        'cantitate': '1',
                        'pret_unitar': '1200',
                        'cota_tva': '21',
                        'DELETE': False,
                    }
                ]),
            },
        )
        self.assertEqual(r_edit.status_code, 302)
        c.refresh_from_db()
        self.assertEqual(c.obiect, 'Suport tehnic extins')
        self.assertTrue(bool(c.fisier))

        # 3. Descărcare fișier contract
        r_dl = self.client.get(f'/contracte/{c.pk}/fisier/')
        self.assertEqual(r_dl.status_code, 200)
        r_dl.close()

        # 4. Act adițional cu PDF + descărcare + ștergere
        act_pdf = SimpleUploadedFile('aa1.pdf', b'%PDF-1.4\n%aa1', content_type='application/pdf')
        r_act = self.client.post(
            f'/contracte/{c.pk}/act-nou/',
            data={'numar': 'AA-1', 'data': '2026-04-01', 'descriere': 'Prelungire', 'fisier': act_pdf},
        )
        self.assertEqual(r_act.status_code, 302)
        act = ActAditional.objects.get(contract=c, numar='AA-1')

        r_act_dl = self.client.get(f'/contracte/act/{act.pk}/fisier/')
        self.assertEqual(r_act_dl.status_code, 200)
        r_act_dl.close()

        # 5. Emite factură direct din view
        r_fac = self.client.post(
            f'/contracte/{c.pk}/genereaza-factura/',
            data=json.dumps({'emite': True, 'data_emitere': '2026-04-01'}),
            content_type='application/json',
        )
        self.assertEqual(r_fac.status_code, 302)
        self.assertEqual(Factura.objects.filter(contract=c).count(), 1)

        # 6. Schimbare stare
        r_st = self.client.post(
            f'/contracte/{c.pk}/stare/',
            data=json.dumps({'stare': 'suspendat'}),
            content_type='application/json',
        )
        self.assertEqual(r_st.status_code, 302)
        c.refresh_from_db()
        self.assertEqual(c.stare, 'suspendat')

        # 7. Verificare izolare între firme (404 pentru contractul altei firme)
        self.assertEqual(self.client.get(f'/contracte/{self.contract_f2.pk}/').status_code, 404)
        self.assertEqual(self.client.post(f'/contracte/{self.contract_f2.pk}/sterge/').status_code, 404)

        # 8. Dashboard include lista contracte_expira / contracte_facturare
        r_dash = self.client.get('/')
        dash_page = inertia_page(r_dash)
        self.assertIn('contracte_expira', dash_page['props'])
        self.assertIn('contracte_facturare', dash_page['props'])

        # 9. Ștergere act și ștergere contract
        self.assertEqual(self.client.post(f'/contracte/act/{act.pk}/sterge/').status_code, 302)
        self.assertFalse(ActAditional.objects.filter(pk=act.pk).exists())
        self.assertEqual(self.client.post(f'/contracte/{c.pk}/sterge/').status_code, 302)
        self.assertFalse(Contract.objects.filter(pk=c.pk).exists())
