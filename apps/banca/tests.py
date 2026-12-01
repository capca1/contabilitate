import datetime as dt
import io
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from apps.dosar.services import lipsuri
from apps.efactura.models import DocumentSPV
from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.firme.models import AccesFirma, Firma

from .models import ContBancar, ImportExtras, Potrivire, TranzactieBancara
from .services import citire, importer, potrivire
from .services import mapare as mp

IBAN_ING = 'RO51INGB0001000000018827'
IBAN_REV = 'RO28BTRLRONCRT0CW5866701'

REVOLUT_CSV = (
    'Date started (UTC),Date completed (UTC),ID,Type,State,Description,Reference,Payer,Card number,Card label,Card state,'
    'Orig currency,Orig amount,Payment currency,Amount,Total amount,Exchange rate,Fee,Fee currency,Balance,Account,'
    'Beneficiary account number,Beneficiary sort code or routing number,Beneficiary IBAN,Beneficiary BIC,MCC,'
    'Related transaction id,Spend program\n'
    f'2026-10-05 09:00:00,2026-10-05 09:01:10,tx-1,TRANSFER,COMPLETED,Doba Livia DLEC 0152,DLEC 0152,,,,,RON,500.00,RON,-500.00,-500.00,,0.00,RON,1500.00,Main,,,{IBAN_REV},BTRLRO22,,,\n'
    '2026-10-06 10:00:00,2026-10-06 10:00:30,tx-2,TRANSFER,DECLINED,Plata refuzata,,,,,,RON,10.00,RON,-10.00,-10.00,,0.00,RON,1500.00,Main,,,,,,,\n'
    '2026-10-09 11:00:00,2026-10-09 11:00:20,tx-3,TOPUP,COMPLETED,Incasare PORKPROD CAP0621,CAP0621,PORKPROD SRL,,,,RON,9000.00,RON,9000.00,9000.00,,0.00,RON,10500.00,Main,,,,,,,\n'
)


def ing_xlsx() -> bytes:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(['Extras de cont'])
    ws.append([f'Cont: {IBAN_ING}'])
    ws.append(['Perioada: 01.10.2026 - 12.10.2026'])
    ws.append([])
    ws.append(['Data', 'Detalii tranzactie', 'Debit', 'Credit', 'Sold'])
    ws.append([dt.datetime(2026, 10, 6), 'Plata DIGI ROMANIA FDB26 72804798', '170,14', None, '12.829,86'])
    ws.append([dt.datetime(2026, 10, 7), 'Comision administrare cont', '12,00', None, '12.817,86'])
    ws.append(['08.10.2026', 'Incasare', None, '1.234,56', '14.052,42'])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def firma(cif='10101010'):
    return Firma.objects.create(denumire='Test SRL', cif=cif, platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


class ValoriTests(TestCase):
    def test_sume_ro_si_en(self):
        for brut, asteptat in [('1.234,56', '1234.56'), ('1,234.56', '1234.56'), ('-500.00', '-500.00'), ('(100,00)', '-100.00'),
                               ('12,5', '12.50'), ('1.234', '1234.00'), ('1 234,50 RON', '1234.50'), (170.14, '170.14'),
                               ('9000', '9000.00'), ('', None), ('abc', None)]:
            v = mp.parse_suma(brut)
            self.assertEqual(None if v is None else str(v), asteptat, brut)

    def test_date(self):
        self.assertEqual(mp.parse_data('06.10.2026'), dt.date(2026, 10, 6))
        self.assertEqual(mp.parse_data('2026-10-05 09:01:10'), dt.date(2026, 10, 5))
        self.assertEqual(mp.parse_data(dt.datetime(2026, 10, 7, 3)), dt.date(2026, 10, 7))
        self.assertIsNone(mp.parse_data('nu e dată'))


class CitireTests(TestCase):
    def test_revolut_csv_antet_si_mapare(self):
        t = citire.citeste(REVOLUT_CSV.encode(), 'revolut.csv')
        self.assertEqual(len(t.randuri), 3)
        m = mp.ghiceste(t.antet)
        antet = t.antet
        self.assertEqual(antet[m['data']], 'Date completed (UTC)')
        self.assertEqual(antet[m['suma']], 'Amount')
        self.assertEqual(antet[m['iban_contrapartida']], 'Beneficiary IBAN')
        self.assertEqual(antet[m['stare_banca']], 'State')
        self.assertEqual(antet[m['sold']], 'Balance')

    def test_ing_xlsx_titlu_iban_si_debit_credit(self):
        t = citire.citeste(ing_xlsx(), 'ing.xlsx')
        self.assertEqual(t.antet[:3], ['Data', 'Detalii tranzactie', 'Debit'])
        self.assertEqual(t.iban_gasite, [IBAN_ING])
        m = mp.ghiceste(t.antet)
        self.assertIn('debit', m)
        self.assertIn('credit', m)
        self.assertNotIn('suma', m)

    def test_format_neacceptat(self):
        with self.assertRaises(citire.EroareFisier):
            citire.citeste(b'x', 'extras.xls')
        with self.assertRaises(citire.EroareFisier):
            citire.citeste(b'x', 'extras.pdf')

    def test_codare_cp1250_si_separator_punct_virgula(self):
        text = 'Data;Descriere;Suma;Sold\n06.10.2026;Plată Şerban;-12,50;100,00\n'
        t = citire.citeste(text.encode('cp1250'), 'e.csv')
        self.assertEqual(t.randuri[0][1], 'Plată Şerban')


class ImportTests(TestCase):
    def setUp(self):
        self.f = firma()
        self.cont = ContBancar.objects.create(firma=self.f, banca='revolut', iban=IBAN_REV)

    def _import(self, continut, nume, cont=None):
        tabel = citire.citeste(continut, nume)
        imp = ImportExtras.objects.create(firma=self.f, nume_original=nume, hash_fisier=importer.hash_continut(continut))
        return importer.importa(imp, tabel, mp.ghiceste(tabel.antet), cont or self.cont)

    def test_revolut_sare_refuzatele_si_dedup(self):
        r = self._import(REVOLUT_CSV.encode(), 'a.csv')
        self.assertEqual({k: r[k] for k in ('noi', 'duplicate', 'sarite')}, {'noi': 2, 'duplicate': 0, 'sarite': 1})
        t = TranzactieBancara.objects.get(id_extern='tx-1')
        self.assertEqual((t.suma, t.moneda, t.iban_contrapartida, t.sold), (Decimal('-500.00'), 'RON', IBAN_REV, Decimal('1500.00')))
        # alt fișier cu aceleași tranzacții (alt hash) → duplicate
        r2 = self._import((REVOLUT_CSV + '\n').encode(), 'b.csv')
        self.assertEqual(r2['noi'], 0)
        self.assertEqual(TranzactieBancara.objects.count(), 2)

    def test_ing_debit_credit_semn_si_formate(self):
        cont = ContBancar.objects.create(firma=self.f, banca='ing', iban=IBAN_ING)
        r = self._import(ing_xlsx(), 'ing.xlsx', cont)
        self.assertEqual(r['noi'], 3)
        sume = {t.descriere[:6]: t.suma for t in TranzactieBancara.objects.filter(cont=cont)}
        self.assertEqual(sume['Plata '], Decimal('-170.14'))
        self.assertEqual(sume['Incasa'], Decimal('1234.56'))
        self.assertEqual(TranzactieBancara.objects.get(descriere__startswith='Plata').sold, Decimal('12829.86'))

    def test_randuri_identice_in_acelasi_fisier_nu_se_pierd(self):
        csv_text = 'Data,Descriere,Suma\n06.10.2026,Cafea,-10.00\n06.10.2026,Cafea,-10.00\n'
        r = self._import(csv_text.encode(), 'x.csv')
        self.assertEqual(r['noi'], 2)
        self.assertEqual(self._import(csv_text.encode() + b'\n', 'y.csv')['noi'], 0)

    def test_mapare_incompleta_refuzata(self):
        tabel = citire.citeste(REVOLUT_CSV.encode(), 'a.csv')
        imp = ImportExtras.objects.create(firma=self.f, nume_original='a', hash_fisier='h')
        with self.assertRaises(ValueError):
            importer.importa(imp, tabel, {'descriere': 5}, self.cont)


class PotrivireTests(TestCase):
    def setUp(self):
        self.f = firma('20202020')
        self.cont = ContBancar.objects.create(firma=self.f, banca='revolut', iban=IBAN_REV)

    def _tr(self, suma, descriere, iban='', contra='', zi=5):
        return TranzactieBancara.objects.create(
            firma=self.f, cont=self.cont, data=dt.date(2026, 10, zi), suma=Decimal(suma), descriere=descriere,
            iban_contrapartida=iban, contrapartida=contra, cheie_dedup=f'k{TranzactieBancara.objects.count()}')

    def _doc(self, numar='DLEC 0152', suma='500.00', iban=IBAN_REV, nume='DOBA LIVIA -EXPERT CONTABIL'):
        return DocumentSPV.objects.create(firma=self.f, id_anaf=f'a{DocumentSPV.objects.count()}', tip='FACTURA PRIMITA',
                                          stare='parsat', numar_factura=numar, furnizor_nume=nume, iban_furnizor=iban,
                                          valoare_totala=Decimal(suma), moneda='RON', furnizor_cif='15458395')

    def test_plata_potrivita_pe_iban_numar_si_suma(self):
        doc = self._doc()
        t = self._tr('-500.00', 'Plata DLEC 0152', iban=IBAN_REV)
        c = potrivire.candidati(t)
        self.assertEqual(c[0]['obj'], doc)
        self.assertGreaterEqual(c[0]['scor'], 90)

    def test_fara_indicii_nu_propune(self):
        self._doc()
        t = self._tr('-77.00', 'Cumparaturi diverse')
        self.assertEqual(potrivire.candidati(t), [])

    def test_confirmare_marcheaza_documentul_platit_si_anularea_il_redeschide(self):
        doc = self._doc()
        t = self._tr('-500.00', 'DLEC 0152', iban=IBAN_REV, zi=7)
        potrivire.propune([t])
        p = t.potriviri.get()
        self.assertFalse(p.confirmata)
        potrivire.confirma(p)
        doc.refresh_from_db(), t.refresh_from_db()
        self.assertEqual((t.stare, doc.platita_la), ('potrivita', dt.date(2026, 10, 7)))
        potrivire.anuleaza(t)
        doc.refresh_from_db(), t.refresh_from_db()
        self.assertEqual((t.stare, doc.platita_la), ('nepotrivita', None))

    def test_incasare_potrivita_cu_factura_emisa(self):
        c = Client.objects.create(firma=self.f, denumire='PORKPROD SRL', cif='18595092', adresa='S', oras='A', judet='RO-AR')
        s = SerieFactura.objects.create(firma=self.f, serie='CAP', urmatorul_numar=621)
        fa = Factura.objects.create(firma=self.f, client=c, serie=s, data_emitere=dt.date(2026, 8, 18))
        LinieFactura.objects.create(factura=fa, denumire='S', pret_unitar=Decimal('9000'), cota_tva=Decimal('0'))
        fa.emite()
        fa.mediu_trimitere = 'prod'
        fa.save()
        t = self._tr('9000.00', 'Incasare PORKPROD CAP0621', contra='PORKPROD SRL', zi=9)
        cand = potrivire.candidati(t)
        self.assertEqual(cand[0]['obj'], fa)
        p = potrivire.propune([t]) and t.potriviri.get()
        potrivire.confirma(p)
        fa.refresh_from_db()
        self.assertEqual(fa.incasata_la, dt.date(2026, 10, 9))

    def test_confirma_sigure_doar_cu_candidat_clar(self):
        self._doc()
        t = self._tr('-500.00', 'DLEC 0152', iban=IBAN_REV)
        potrivire.propune([t])
        self.assertEqual(potrivire.confirma_sigure(self.f), 1)

    def test_facturile_de_test_nu_se_potrivesc(self):
        c = Client.objects.create(firma=self.f, denumire='X SRL', cif='1', adresa='S', oras='A', judet='RO-AR')
        s = SerieFactura.objects.create(firma=self.f, serie='TST')
        fa = Factura.objects.create(firma=self.f, client=c, serie=s)
        LinieFactura.objects.create(factura=fa, denumire='S', pret_unitar=Decimal('100'), cota_tva=Decimal('0'))
        fa.emite()
        fa.mediu_trimitere = 'test'
        fa.save()
        self.assertEqual(potrivire.candidati(self._tr('100.00', 'TST0001 incasare')), [])


class VederiTests(TestCase):
    def setUp(self):
        self.u = get_user_model().objects.create_user('b', password='p')
        self.f = firma('30303030')
        AccesFirma.objects.create(user=self.u, firma=self.f)
        self.client.login(username='b', password='p')

    def _incarca(self, continut, nume):
        return self.client.post('/banca/importa/', {'fisier': SimpleUploadedFile(nume, continut)})

    def test_flux_complet_incarcare_mapare_previzualizare_import(self):
        from apps.firme.test_helpers import inertia_page

        r = self._incarca(REVOLUT_CSV.encode(), 'rev.csv')
        imp = ImportExtras.objects.get()
        self.assertRedirects(r, f'/banca/import/{imp.pk}/')
        pagina = self.client.get(f'/banca/import/{imp.pk}/')
        self.assertEqual(inertia_page(pagina)['component'], 'Banca/Mapare')
        self.assertTrue(inertia_page(pagina)['props']['campuri'])
        tabel = citire.citeste(REVOLUT_CSV.encode(), 'rev.csv')
        date = {f'col_{k}': v for k, v in mp.ghiceste(tabel.antet).items()}
        date.update(cont='nou', nou_banca='revolut', nou_iban=IBAN_REV, nou_moneda='RON')
        prev = self.client.post(f'/banca/import/{imp.pk}/', {**date, 'actiune': 'previzualizeaza'})
        self.assertEqual(len(inertia_page(prev)['props']['normalizate']), 2)
        self.assertEqual(TranzactieBancara.objects.count(), 0)
        fin = self.client.post(f'/banca/import/{imp.pk}/', {**date, 'actiune': 'importa'})
        self.assertRedirects(fin, '/banca/tranzactii/')
        self.assertEqual(TranzactieBancara.objects.count(), 2)
        self.assertEqual(ContBancar.objects.get().banca, 'revolut')
        # același fișier a doua oară: avertisment, fără import nou
        self._incarca(REVOLUT_CSV.encode(), 'rev2.csv')
        self.assertEqual(ImportExtras.objects.count(), 1)

    def test_paginile_se_randeaza_si_filtrele_merg(self):
        from apps.firme.test_helpers import inertia_page

        cont = ContBancar.objects.create(firma=self.f, banca='ing', iban=IBAN_ING)
        TranzactieBancara.objects.create(firma=self.f, cont=cont, data=dt.date(2026, 10, 6), suma=Decimal('-170.14'),
                                         descriere='DIGI', cheie_dedup='x1')
        for url in ['/banca/', '/banca/tranzactii/', f'/banca/tranzactii/?cont={cont.pk}&dir=plati&stare=nepotrivita&luna=2026-10',
                    '/banca/tranzactii/?banca=revolut', '/banca/importuri/', '/banca/conturi/nou/', f'/banca/conturi/{cont.pk}/',
                    f'/banca/tranzactii/{TranzactieBancara.objects.get().pk}/', '/banca/tranzactii/export.csv']:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(inertia_page(self.client.get('/banca/tranzactii/?banca=revolut'))['props']['items'], [])
        self.assertEqual(inertia_page(self.client.get('/banca/tranzactii/?banca=ing'))['props']['items'][0]['descriere'], 'DIGI')

    def test_izolare_intre_firme(self):
        alta = firma('40404040')
        cont = ContBancar.objects.create(firma=alta, iban=IBAN_ING)
        t = TranzactieBancara.objects.create(firma=alta, cont=cont, data=dt.date(2026, 10, 6), suma=Decimal('-1'), cheie_dedup='z')
        self.assertEqual(self.client.get(f'/banca/tranzactii/{t.pk}/').status_code, 404)
        self.assertEqual(self.client.post(f'/banca/tranzactii/{t.pk}/marcheaza/', {'actiune': 'ignora'}).status_code, 404)
        self.assertEqual(self.client.get(f'/banca/conturi/{cont.pk}/').status_code, 404)

    def test_plati_fara_document_apar_in_lipsurile_dosarului(self):
        cont = ContBancar.objects.create(firma=self.f, iban=IBAN_ING)
        t = TranzactieBancara.objects.create(firma=self.f, cont=cont, data=dt.date(2026, 10, 6), suma=Decimal('-170.14'),
                                             cheie_dedup='d1')
        chei = [l['cheie'] for l in lipsuri.analizeaza(self.f, dt.date(2026, 10, 1))['lipsuri']]
        self.assertIn('banca_fara_document', chei)
        self.client.post(f'/banca/tranzactii/{t.pk}/marcheaza/', {'actiune': 'fara_document', 'nota': 'taxă'})
        chei = [l['cheie'] for l in lipsuri.analizeaza(self.f, dt.date(2026, 10, 1))['lipsuri']]
        self.assertNotIn('banca_fara_document', chei)

    def test_stergere_import_desface_potrivirile(self):
        cont = ContBancar.objects.create(firma=self.f, iban=IBAN_REV)
        doc = DocumentSPV.objects.create(firma=self.f, id_anaf='q', tip='FACTURA PRIMITA', stare='parsat', numar_factura='F1',
                                         valoare_totala=Decimal('10'), moneda='RON', iban_furnizor=IBAN_REV)
        imp = ImportExtras.objects.create(firma=self.f, cont=cont, nume_original='x.csv', hash_fisier='h', stare='importat')
        t = TranzactieBancara.objects.create(firma=self.f, cont=cont, import_extras=imp, data=dt.date(2026, 10, 6),
                                             suma=Decimal('-10'), descriere='F1', iban_contrapartida=IBAN_REV, cheie_dedup='k')
        potrivire.propune([t])
        potrivire.confirma(t.potriviri.get())
        self.client.post(f'/banca/import/{imp.pk}/anuleaza/')
        doc.refresh_from_db()
        self.assertIsNone(doc.platita_la)
        self.assertEqual(TranzactieBancara.objects.count(), 0)
