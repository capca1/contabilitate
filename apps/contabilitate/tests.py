import datetime as dt
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from apps.banca.models import ContBancar, Potrivire, TranzactieBancara
from apps.efactura.models import DocumentSPV
from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.firme.models import AccesFirma, Firma
from apps.firme.test_helpers import inertia_page
from apps.persoane.models import Persoana, RolPersoana
from apps.persoane.services import obligatii as sv_ob
from apps.persoane.services import solduri as sv_pers

from .models import ContContabil, NotaContabila, SoldInitial
from .seed_plan import asigura_plan_general
from .services import balanta as sv_bal
from .services import generare as sv_gen
from .services import inchidere as sv_inc


class ContabilitateCoreTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        asigura_plan_general()
        cls.user = get_user_model().objects.create_user('contabil', password='p')
        cls.firma1 = Firma.objects.create(
            denumire='Alfa Conta SRL', cif='11110001', platitor_tva=True,
            adresa='Str. A', oras='Arad', judet='RO-AR',
        )
        cls.firma2 = Firma.objects.create(
            denumire='Beta Conta SRL', cif='22220002', platitor_tva=False,
            adresa='Str. B', oras='Arad', judet='RO-AR',
        )
        AccesFirma.objects.create(user=cls.user, firma=cls.firma1)

    def setUp(self):
        self.client.force_login(self.user)
        s = self.client.session
        s['firma_id'] = self.firma1.pk
        s.save()

    def test_plan_comun_si_analitice_izolate(self):
        # Planul general OMFP este vizibil în ambele firme
        self.assertIsNotNone(ContContabil.rezolva_cod(self.firma1, '5121'))
        self.assertIsNotNone(ContContabil.rezolva_cod(self.firma2, '5121'))

        # Analitic propriu pe firma1 nu e vizibil în firma2
        p5121 = ContContabil.rezolva_cod(self.firma1, '5121')
        r = self.client.post(
            '/contabilitate/plan/analitic/',
            data=json.dumps({
                'parinte_id': p5121.pk,
                'cod': 'BT',
                'denumire': 'Banca Transilvania RON',
                'tip': 'A',
            }),
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 302)
        a = ContContabil.objects.get(firma=self.firma1, cod='5121.BT')
        self.assertIsNotNone(ContContabil.rezolva_cod(self.firma1, '5121.BT'))
        self.assertIsNone(ContContabil.rezolva_cod(self.firma2, '5121.BT'))
        self.assertEqual(a.parinte_id, p5121.pk)

    def test_solduri_initiale_balanta_inchidere_si_blocaj_perioada(self):
        # 1. Solduri inițiale echilibrate la 2026-01-01: 5121 = 10000 D, 1012 = 200 C, 1171 = 9800 C
        r_si = self.client.post(
            '/contabilitate/solduri-initiale/',
            data=json.dumps({
                'data': '2026-01-01',
                'randuri': [
                    {'cont_id': ContContabil.rezolva_cod(self.firma1, '5121').pk, 'debit': '10000', 'credit': '0'},
                    {'cont_id': ContContabil.rezolva_cod(self.firma1, '1012').pk, 'debit': '0', 'credit': '200'},
                    {'cont_id': ContContabil.rezolva_cod(self.firma1, '1171').pk, 'debit': '0', 'credit': '9800'},
                ],
            }),
            content_type='application/json',
        )
        self.assertEqual(r_si.status_code, 302)
        self.assertEqual(SoldInitial.objects.filter(firma=self.firma1).count(), 3)

        # 2. Preluare automată din Factură emisă, e-Factura primită, Bancă și Persoană în 2026-02
        cli = Client.objects.create(
            firma=self.firma1, denumire='Client X SRL', cif='33330003',
            adresa='Str C', oras='Cluj', judet='RO-CJ',
        )
        serie = SerieFactura.objects.create(firma=self.firma1, serie='AC', implicita=True)
        fac = Factura.objects.create(
            firma=self.firma1, client=cli, serie=serie,
            data_emitere=dt.date(2026, 2, 10), mediu_trimitere='prod',
        )
        LinieFactura.objects.create(
            factura=fac, denumire='Servicii', pret_unitar=Decimal('1000'), cota_tva=Decimal('21'),
        )
        fac.emite()

        # Factură primită din SPV (500 + 105 TVA = 605)
        DocumentSPV.objects.create(
            firma=self.firma1, id_anaf='spv-1', tip='FACTURA PRIMITA', stare='parsat',
            numar_factura='F-1', data_emitere=dt.date(2026, 2, 12), furnizor_nume='Furnizor Y',
            valoare_fara_tva=Decimal('500'), valoare_tva=Decimal('105'), valoare_totala=Decimal('605'),
        )

        # Încasare bancară 1210 lei de la Client X
        cont_b = ContBancar.objects.create(firma=self.firma1, banca='ing', iban='RO11INGB0000111122223333')
        tr_inc = TranzactieBancara.objects.create(
            firma=self.firma1, cont=cont_b, data=dt.date(2026, 2, 15),
            suma=Decimal('1210.00'), stare='potrivita', cheie_dedup='tr1',
        )
        Potrivire.objects.create(tranzactie=tr_inc, factura=fac, suma=Decimal('1210.00'), confirmata=True)

        # Persoană asociat -> împrumut în bancă 2000 + dividende 1000 brut (100 impozit, 900 net)
        asoc = Persoana.objects.create(firma=self.firma1, nume='Dan Asociat')
        RolPersoana.objects.create(persoana=asoc, rol='asociat', procent_participare=Decimal('100'))
        sv_ob.inregistreaza_obligatie(
            firma=self.firma1, persoana=asoc, tip='dividende',
            data=dt.date(2026, 2, 20), suma_bruta=Decimal('1000'), cota_impozit=Decimal('10'),
        )
        tr_imp = TranzactieBancara.objects.create(
            firma=self.firma1, cont=cont_b, data=dt.date(2026, 2, 21),
            suma=Decimal('2000.00'), stare='nepotrivita', cheie_dedup='tr2',
        )
        sv_pers.aloca_tranzactie(tr_imp, asoc, [('imprumut_asociat', Decimal('2000'))])

        # Rulăm preluarea automată (și verificăm idempotența la a doua rulare!)
        rez1 = sv_gen.preia_note_din_luna(self.firma1, 2026, 2, user=self.user)
        self.assertEqual(rez1['facturi_emise'], 1)
        self.assertEqual(rez1['facturi_primite'], 1)
        self.assertEqual(rez1['obligatii_persoane'], 1)
        self.assertEqual(rez1['banca_potriviri'], 1)
        self.assertEqual(rez1['banca_persoane'], 1)

        rez2 = sv_gen.preia_note_din_luna(self.firma1, 2026, 2, user=self.user)
        self.assertEqual(rez2['total'], 0)

        # 3. Verificăm Balanța înainte de închidere:
        # 5121 are 10000 SI + 1210 + 2000 = 13210 D
        # 4427 = 210 C, 4426 = 105 D -> diferență TVA de plată = 105 (4423)
        # 704 = 1000 C, 628 = 500 D -> rezultat brut = +500
        bal = sv_bal.calculeaza_balanta(self.firma1, 2026, 2)
        self.assertTrue(bal['echilibrat'])
        r_map = {r['cod']: r for r in bal['randuri']}
        self.assertEqual(r_map['5121']['sf_d'], Decimal('13210.00'))
        self.assertEqual(r_map['4111']['sf_d'], Decimal('0.00'))
        self.assertEqual(r_map['4551']['sf_c'], Decimal('2000.00'))
        self.assertEqual(r_map['457']['sf_c'], Decimal('900.00'))

        # 4. Închidere TVA & Închidere 121
        prev = sv_inc.preview_inchidere(self.firma1, 2026, 2)
        self.assertEqual(prev['tva']['diferenta'], Decimal('105.00'))
        self.assertEqual(prev['fiscal']['rezultat_brut'], Decimal('500.00'))
        self.assertEqual(prev['fiscal']['micro_1'], Decimal('10.00'))

        sv_inc.executa_inchidere_tva(self.firma1, 2026, 2, user=self.user)
        sv_inc.executa_inchidere_rezultat(self.firma1, 2026, 2, user=self.user)

        bal_inch = sv_bal.calculeaza_balanta(self.firma1, 2026, 2)
        self.assertTrue(bal_inch['echilibrat'])
        r_inch = {r['cod']: r for r in bal_inch['randuri']}
        self.assertEqual(r_inch['4426']['sf_d'], Decimal('0.00'))
        self.assertEqual(r_inch['4427']['sf_c'], Decimal('0.00'))
        self.assertEqual(r_inch['4423']['sf_c'], Decimal('105.00'))
        self.assertEqual(r_inch['704']['sf_c'], Decimal('0.00'))
        self.assertEqual(r_inch['628']['sf_d'], Decimal('0.00'))
        self.assertEqual(r_inch['121']['sf_c'], Decimal('500.00'))

        # 5. Blocare perioadă -> nu permite note noi până la redeschidere
        sv_inc.seteaza_stare_perioada(self.firma1, 2026, 2, True, user=self.user)
        with self.assertRaises(ValueError):
            sv_bal.creeaza_nota(
                firma=self.firma1, data=dt.date(2026, 2, 28), explicatie='Test blocat',
                linii=[{'cont_debit': '5311', 'cont_credit': '5121', 'suma': Decimal('10')}],
            )
        sv_inc.seteaza_stare_perioada(self.firma1, 2026, 2, False, user=self.user)
        nc = sv_bal.creeaza_nota(
            firma=self.firma1, data=dt.date(2026, 2, 28), explicatie='Ridicare numerar',
            linii=[{'cont_debit': '5311', 'cont_credit': '5121', 'suma': Decimal('100')}],
        )
        self.assertIsNotNone(nc.pk)

        # 6. Fișă de cont și export CSV
        fisa = sv_bal.fisa_cont(
            self.firma1, ContContabil.rezolva_cod(self.firma1, '5121'),
            dt.date(2026, 2, 1), dt.date(2026, 2, 28),
        )
        self.assertEqual(fisa['sold_initial_net'], Decimal('10000.00'))
        self.assertEqual(fisa['sold_final_net'], Decimal('13110.00'))

        csv_r = self.client.get('/contabilitate/balanta/export.csv?luna=2026-02')
        self.assertEqual(csv_r.status_code, 200)
        self.assertIn(b'5121', csv_r.content)

    def test_import_csv_solduri_si_pagini_inertia(self):
        csv_file = SimpleUploadedFile(
            'si.csv',
            b'cont;debit;credit;obs\n5311;500.00;0;Casa\n1012;0;500.00;Capital\n',
            content_type='text/csv',
        )
        r = self.client.post(
            '/contabilitate/solduri-initiale/import-csv/',
            {'data': '2026-01-01', 'fisier': csv_file},
        )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(SoldInitial.objects.filter(firma=self.firma1, data=dt.date(2026, 1, 1)).count(), 2)

        # Descărcare model Excel + re-import .xlsx (inclusiv analitic nou)
        import io
        import openpyxl

        r_xlsx = self.client.get('/contabilitate/solduri-initiale/model.xlsx?data=2026-01-01')
        self.assertEqual(r_xlsx.status_code, 200)
        wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
        ws = wb['Solduri Initiale']
        ws.append(['5121.BT', 'Banca Transilvania', 'A', 2500.0, 0.0, 'Preluat din PDF'])
        ws.append(['4551', 'Asociati conturi curente', 'P', 0.0, 2500.0, 'Preluat din PDF'])
        ws.append(['4511', 'Decontari intre entitatile afiliate', 'B', 10000.0, 0.0, 'Cont OMFP 4511'])
        ws.append(['451101', 'Decontari afiliat Alpha SRL', 'A', 0.0, 10000.0, 'Analitic fara punct'])
        out_buf = io.BytesIO()
        wb.save(out_buf)
        xlsx_file = SimpleUploadedFile(
            'model_completat.xlsx',
            out_buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        r_imp = self.client.post(
            '/contabilitate/solduri-initiale/import-csv/',
            {'data': '2026-01-01', 'fisier': xlsx_file},
        )
        self.assertEqual(r_imp.status_code, 302)
        self.assertIsNotNone(ContContabil.rezolva_cod(self.firma1, '5121.BT'))
        self.assertIsNotNone(ContContabil.rezolva_cod(self.firma1, '4511'))
        analitic = ContContabil.rezolva_cod(self.firma1, '451101')
        self.assertIsNotNone(analitic)
        self.assertEqual(analitic.parinte.cod, '4511')
        self.assertEqual(analitic.denumire, 'Decontari afiliat Alpha SRL')
        self.assertEqual(SoldInitial.objects.filter(firma=self.firma1, data=dt.date(2026, 1, 1)).count(), 6)

        for url, comp in (
            ('/contabilitate/plan/', 'Contabilitate/PlanConturi'),
            ('/contabilitate/solduri-initiale/', 'Contabilitate/SolduriInitiale'),
            ('/contabilitate/note/', 'Contabilitate/NoteContabile'),
            ('/contabilitate/note/noua/', 'Contabilitate/NotaForm'),
            ('/contabilitate/fisa/5121/', 'Contabilitate/FisaCont'),
            ('/contabilitate/inchidere/', 'Contabilitate/InchidereLuna'),
            ('/contabilitate/balanta/', 'Contabilitate/Balanta'),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            self.assertEqual(inertia_page(resp)['component'], comp, url)
