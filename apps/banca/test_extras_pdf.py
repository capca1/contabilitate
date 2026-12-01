"""Extrase PDF: recunoaștere cont/lună, verificare față de CSV, lipsuri și pachetul lunar (PDF + CSV alăturat)."""
import datetime as dt
import io
import shutil
import tempfile
import zipfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from apps.dosar.models import DocumentContabil
from apps.dosar.services import export, lipsuri
from apps.firme.models import AccesFirma, Firma

from .models import ContBancar, ExtrasPDF, Potrivire, TranzactieBancara
from .services import extras_pdf as ep

MEDIA = tempfile.mkdtemp(prefix='media_test_')
IBAN = 'RO49AAAA1B31007593840000'
OCT = dt.date(2026, 10, 1)


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)


def pdf(linii) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for i, l in enumerate(linii):
        c.drawString(40, 800 - i * 16, l)
    c.save()
    return buf.getvalue()


REVOLUT = ['Account statement', f'IBAN {IBAN}', 'Account transactions from 1 October 2026 to 31 October 2026',
           'Opening balance 1,000.00', 'Closing balance 1,234.56']
ING = ['Extras de cont', f'Cont {IBAN[:4]} {IBAN[4:8]} {IBAN[8:12]} {IBAN[12:]}', 'Perioada: 01.10.2026 - 31.10.2026',
       'Sold final 1.234,56 RON']


def firma():
    return Firma.objects.create(denumire='Test SRL', cif='80808080', platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


def cont(f):
    return ContBancar.objects.create(firma=f, iban=IBAN, banca='revolut', moneda='RON')


def tr(f, c, zi=5, suma='-50.00', sold='1234.56'):
    return TranzactieBancara.objects.create(firma=f, cont=c, data=dt.date(2026, 10, zi), suma=Decimal(suma), moneda='RON',
                                            descriere='plata test', sold=Decimal(sold) if sold else None, cheie_dedup=f'{zi}{suma}')


class CitirePdfTests(TestCase):
    def test_perioada_si_sold_in_ambele_formate(self):
        for linii in (REVOLUT, ING):
            text = ep.text_pdf(pdf(linii))
            self.assertEqual(ep.perioada(text), (dt.date(2026, 10, 1), dt.date(2026, 10, 31)))
            self.assertEqual(ep.luna_din_perioada(*ep.perioada(text)), OCT)
            self.assertEqual(ep.sold_final(text), Decimal('1234.56'))

    def test_contul_se_recunoaste_dupa_iban_chiar_cu_spatii(self):
        f = firma()
        c = cont(f)
        for linii in (REVOLUT, ING):
            self.assertEqual(ep.analizeaza(f, 'x.pdf', pdf(linii))['cont'], c)

    def test_iban_necunoscut_nu_se_ghiceste(self):
        self.assertIsNone(ep.analizeaza(firma(), 'x.pdf', pdf(REVOLUT))['cont'])


@override_settings(MEDIA_ROOT=MEDIA)
class SalvareSiVerificareTests(TestCase):
    def setUp(self):
        self.f = firma()
        self.c = cont(self.f)

    def test_salvare_automata_cu_verificare_ok(self):
        tr(self.f, self.c)
        e = ep.salveaza(self.f, 'extras.pdf', pdf(REVOLUT))
        self.assertEqual((e.cont, e.luna, e.sold_final, e.verificare), (self.c, OCT, Decimal('1234.56'), 'ok'))

    def test_sold_diferit_este_neconcordant(self):
        tr(self.f, self.c, sold='999.00')
        self.assertEqual(ep.salveaza(self.f, 'extras.pdf', pdf(REVOLUT)).verificare, 'neconcordant')

    def test_fara_csv_ramane_neverificat(self):
        e = ep.salveaza(self.f, 'extras.pdf', pdf(REVOLUT))
        self.assertEqual(e.verificare, 'neverificat')
        self.assertIn('CSV', e.mesaj)

    def test_duplicat_non_pdf_si_nerecunoscut(self):
        continut = pdf(REVOLUT)                                   # aceiași octeți (reportlab pune ora în PDF)
        ep.salveaza(self.f, 'a.pdf', continut)
        with self.assertRaises(ep.EroareExtras):
            ep.salveaza(self.f, 'b.pdf', continut)
        with self.assertRaises(ep.EroareExtras):
            ep.salveaza(self.f, 'c.pdf', b'nu e pdf')
        with self.assertRaises(ep.EroareExtras):
            ep.salveaza(self.f, 'd.pdf', pdf(['fara iban', 'fara data']))
        e = ep.salveaza(self.f, 'd.pdf', pdf(['fara iban', 'fara data']), cont=self.c, luna=OCT)       # alegere manuală
        self.assertEqual(e.luna, OCT)


@override_settings(MEDIA_ROOT=MEDIA)
class DosarCuExtraseTests(TestCase):
    def setUp(self):
        self.f = firma()
        self.c = cont(self.f)
        tr(self.f, self.c)

    def test_lipseste_pdf_apoi_dispare_din_lipsuri(self):
        chei = [l['cheie'] for l in lipsuri.analizeaza(self.f, OCT)['lipsuri']]
        self.assertIn(f'extras_pdf:{self.c.pk}', chei)
        ep.salveaza(self.f, 'extras.pdf', pdf(REVOLUT))
        chei = [l['cheie'] for l in lipsuri.analizeaza(self.f, OCT)['lipsuri']]
        self.assertNotIn(f'extras_pdf:{self.c.pk}', chei)

    def test_pachetul_contine_pdf_si_csv_alaturat(self):
        ep.salveaza(self.f, 'extras.pdf', pdf(REVOLUT))
        z = zipfile.ZipFile(io.BytesIO(export.construieste_zip(self.f, OCT)['continut']))
        nume = [n for n in z.namelist() if n.startswith('04_Extrase_bancare/')]
        self.assertEqual(len(nume), 2)
        self.assertTrue(any(n.endswith('_extras.pdf') for n in nume) and any(n.endswith('_tranzactii.csv') for n in nume))
        csv_ = z.read([n for n in nume if n.endswith('.csv')][0]).decode('utf-8-sig')
        self.assertIn('plata test', csv_)
        self.assertIn('2026-10-05', csv_)

    def test_fara_pdf_pachetul_are_csv_si_avertizare(self):
        z = zipfile.ZipFile(io.BytesIO(export.construieste_zip(self.f, OCT)['continut']))
        self.assertEqual(len([n for n in z.namelist() if n.startswith('04_Extrase_bancare/')]), 1)
        self.assertIn('Extrasul PDF', z.read('00_Lipsuri.txt').decode())

    def test_csv_arata_documentul_asociat(self):
        d = DocumentContabil(firma=self.f, luna=OCT, nume_original='bon.jpg', partener='Benzinarie')
        d.fisier.save('bon.jpg', ContentFile(b'x'), save=False)
        d.save()
        Potrivire.objects.create(tranzactie=TranzactieBancara.objects.get(), document_contabil=d, suma=Decimal('50'), confirmata=True)
        self.assertIn('bon.jpg', ep.csv_luna(self.c, OCT).decode('utf-8'))


@override_settings(MEDIA_ROOT=MEDIA)
class VederiExtrasPdfTests(TestCase):
    def setUp(self):
        self.f = firma()
        self.c = cont(self.f)
        tr(self.f, self.c)
        u = get_user_model().objects.create_user('ex', password='p')
        AccesFirma.objects.create(user=u, firma=self.f)
        self.client.login(username='ex', password='p')

    def test_incarcare_listare_descarcare_stergere(self):
        from apps.firme.test_helpers import flash_text, inertia_page

        r = self.client.post('/banca/extrase-pdf/', {'fisiere': [SimpleUploadedFile('extras.pdf', pdf(REVOLUT))]}, follow=True)
        self.assertIn('1 extras(e) PDF încărcate', flash_text(r))
        e = ExtrasPDF.objects.get()
        randuri = inertia_page(self.client.get('/banca/extrase-pdf/'))['props']['randuri']
        self.assertEqual(randuri[0]['celule'][0]['pdf']['verificare_display'], 'Concordă cu CSV')
        r = self.client.get(f'/banca/extrase-pdf/{e.pk}/')
        self.assertEqual(r['Content-Type'], 'application/pdf')
        r.close()                                                    # Windows: fișierul deschis nu se poate șterge
        self.client.post(f'/banca/extrase-pdf/{e.pk}/sterge/')
        self.assertEqual(ExtrasPDF.objects.count(), 0)

    def test_extras_nerecunoscut_da_eroare_clara(self):
        from apps.firme.test_helpers import flash_text

        r = self.client.post('/banca/extrase-pdf/', {'fisiere': [SimpleUploadedFile('x.pdf', pdf(['nimic']))]}, follow=True)
        self.assertIn('alege-l manual', flash_text(r))

    def test_izolare_intre_firme(self):
        alta = Firma.objects.create(denumire='Alta', cif='90909090', platitor_tva=False, adresa='S', oras='A', judet='RO-AR')
        c2 = ContBancar.objects.create(firma=alta, iban='RO51INGB0001000000018827', banca='ing')
        e = ExtrasPDF.objects.create(firma=alta, cont=c2, luna=OCT, nume_original='x.pdf', hash_fisier='h',
                                     fisier=SimpleUploadedFile('x.pdf', b'%PDF'))
        self.assertEqual(self.client.get(f'/banca/extrase-pdf/{e.pk}/').status_code, 404)
