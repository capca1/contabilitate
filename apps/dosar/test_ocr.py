"""OCR pentru documente scanate/fotografiate (Tesseract simulat în teste; OCR-ul real se verifică în containerul Docker)."""
import datetime as dt
import io
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from apps.dosar.services import documente as sd, extragere, ocr
from apps.firme.models import AccesFirma, Firma

from .models import DocumentContabil

BON_OCR = """SC PRESTIGE SRL
CUI: RO 12345678   Str. Exemplu 1, Arad
BON FISCAL Nr. 0001234
Data: 24.09.2026  Ora 14:32
MOTORINA 25,12 L x 7,10     178,35
BENZINA   40,00 L x 6,41     256,40
TOTAL 434,75 RON
TVA 19%  69,41
"""
FIRMA_CIF = '80808080'
JPEG = b'\xff\xd8\xff\xe0\x00\x10JFIF fake-image'


def firma():
    return Firma.objects.create(denumire='Test SRL', cif=FIRMA_CIF, platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


def pdf_scanat() -> bytes:
    """PDF fără strat de text (doar o imagine), ca o scanare."""
    from PIL import Image
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    img = Image.new('RGB', (200, 100), 'white')
    c.drawInlineImage(img, 50, 600, 200, 100)
    c.save()
    return buf.getvalue()


def ocr_activ(text=BON_OCR):
    """Simulează Tesseract disponibil, cu textul dat pentru imagini și scanări."""
    return (mock.patch.object(ocr, 'disponibil', return_value=True),
            mock.patch.object(ocr, 'text_din_imagine', return_value=text),
            mock.patch.object(ocr, 'text_din_pdf_scanat', return_value=text))


class ExtragerePrinOcrTests(TestCase):
    def test_poza_de_bon_citita_prin_ocr(self):
        a, b, c = ocr_activ()
        with a, b, c:
            d = extragere.extrage(JPEG, 'bon.jpg', cif_propriu=FIRMA_CIF)
        self.assertTrue(d['ocr'])
        self.assertEqual((d['suma'], d['data'], d['cui'], d['tip']), (Decimal('434.75'), dt.date(2026, 9, 24), '12345678', 'chitanta'))
        self.assertEqual(d['numar'], '0001234')

    def test_pdf_scanat_foloseste_ocr_iar_pdf_cu_text_nu(self):
        a, b, c = ocr_activ()
        with a, b, c as scanat:
            d = extragere.extrage(pdf_scanat(), 'scan.pdf')
            self.assertTrue(d['ocr'])
            self.assertEqual(d['suma'], Decimal('434.75'))
            from .test_externe import FACTURA, pdf_cu_text
            d2 = extragere.extrage(pdf_cu_text(FACTURA), 'f.pdf')
            self.assertNotIn('ocr', d2)                                  # are strat de text: fără OCR
            self.assertEqual(scanat.call_count, 1)

    def test_fara_tesseract_imaginea_ramane_goala(self):
        with mock.patch.object(ocr, 'disponibil', return_value=False):
            self.assertEqual(extragere.extrage(JPEG, 'bon.jpg'), {})

    def test_ocr_dezactivat_din_parametru(self):
        a, b, c = ocr_activ()
        with a, b as img, c:
            self.assertEqual(extragere.extrage(JPEG, 'bon.jpg', ocr=False), {})
            img.assert_not_called()

    def test_text_gol_nu_da_date(self):
        a, b, c = ocr_activ(text='   ')
        with a, b, c:
            d = extragere.extrage(JPEG, 'gol.jpg')
        self.assertEqual((d.get('ocr'), d.get('text')), (True, ''))

    @override_settings(OCR_ENABLED=False)
    def test_dezactivare_din_setari(self):
        self.assertFalse(ocr.disponibil())


class CreareCuOcrTests(TestCase):
    def setUp(self):
        self.f = firma()

    def test_documentul_din_poza_primeste_date_si_marcaj_ocr(self):
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(extragere, 'partener_dupa_cui', return_value='PRESTIGE SRL'):
            d = sd.creeaza(self.f, 'bon.jpg', JPEG)
        self.assertEqual((d.suma, d.data_document, d.partener, d.citit_ocr, d.tip), (Decimal('434.75'), dt.date(2026, 9, 24),
                                                                                       'PRESTIGE SRL', True, 'chitanta'))
        self.assertIn('TOTAL 434,75', d.text_ocr)
        self.assertEqual(d.luna, dt.date(2026, 9, 1))

    def test_fara_ocr_documentul_e_incomplet(self):
        a, b, c = ocr_activ()
        with a, b, c:
            d = sd.creeaza(self.f, 'bon.jpg', JPEG, ocr=False)
        self.assertTrue(d.incomplet)
        self.assertFalse(d.citit_ocr)

    def test_recitirea_nu_suprascrie_ce_a_completat_utilizatorul(self):
        d = sd.creeaza(self.f, 'bon.jpg', JPEG, ocr=False, predefinite={'partener': 'Furnizor ales de mine'})
        d.suma = Decimal('999.99')                         # corectată manual
        d.save()
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(extragere, 'partener_dupa_cui', return_value='ALTCEVA'):
            self.assertTrue(sd.citeste_ocr(d))
        d.refresh_from_db()
        self.assertEqual((d.suma, d.partener), (Decimal('999.99'), 'Furnizor ales de mine'))      # păstrate
        self.assertEqual((d.data_document, d.numar, d.citit_ocr), (dt.date(2026, 9, 24), '0001234', True))   # completate

    def test_recitire_fara_text_sau_fara_ocr(self):
        d = sd.creeaza(self.f, 'bon.jpg', JPEG, ocr=False)
        with mock.patch.object(ocr, 'disponibil', return_value=False):
            self.assertFalse(sd.citeste_ocr(d))
        a, b, c = ocr_activ(text='')
        with a, b, c:
            self.assertFalse(sd.citeste_ocr(d))


class VederiOcrTests(TestCase):
    def setUp(self):
        self.f = firma()
        u = get_user_model().objects.create_user('oc', password='p')
        AccesFirma.objects.create(user=u, firma=self.f)
        self.client.login(username='oc', password='p')

    def test_butonul_ocr_pe_document(self):
        from apps.firme.test_helpers import flash_text, inertia_page

        d = sd.creeaza(self.f, 'bon.jpg', JPEG, ocr=False)
        a, b, c = ocr_activ()
        with a, b, c:
            r = self.client.post(f'/dosar/documente/{d.pk}/ocr/', follow=True)
        d.refresh_from_db()
        self.assertEqual((d.suma, d.citit_ocr), (Decimal('434.75'), True))
        self.assertIn('citit prin OCR', flash_text(r))
        pagina = self.client.get(f'/dosar/documente/{d.pk}/')
        d_prop = inertia_page(pagina)['props']['d']
        self.assertTrue(d_prop['citit_ocr'])
        self.assertTrue(d_prop['text_ocr'])

    def test_ocr_indisponibil_da_mesaj(self):
        from apps.firme.test_helpers import flash_text

        d = sd.creeaza(self.f, 'bon.jpg', JPEG, ocr=False)
        with mock.patch.object(ocr, 'disponibil', return_value=False):
            r = self.client.post(f'/dosar/documente/{d.pk}/ocr/', follow=True)
        self.assertIn('nu este disponibil', flash_text(r))

    def test_incarcarea_e_instantanee_iar_citirea_se_face_in_fundal(self):
        from apps.firme.test_helpers import flash_text, inertia_page

        a, b, c = ocr_activ()
        fisiere = [SimpleUploadedFile(f'b{i}.jpg', JPEG + bytes([i])) for i in range(8)]
        with a, b as img, c:
            r = self.client.post('/dosar/documente/incarca/', {'fisiere': fisiere}, follow=True)
            self.assertEqual(DocumentContabil.objects.count(), 8)
            self.assertEqual(img.call_count, 0)                                   # cererea web nu face OCR
            self.assertEqual(set(DocumentContabil.objects.values_list('procesare', flat=True)), {'coada'})
            self.assertIn('se citesc în fundal', flash_text(r).lower())
            self.assertEqual(inertia_page(self.client.get('/dosar/documente/'))['props']['in_lucru'], 8)
            self.assertEqual(sd.proceseaza_coada(), 8)                             # fundalul le citește pe toate
        self.assertEqual(DocumentContabil.objects.filter(citit_ocr=True, procesare='gata').count(), 8)

    def test_ocr_in_bloc_pune_incompletele_in_coada(self):
        from apps.firme.test_helpers import flash_text

        for i in range(8):
            sd.creeaza(self.f, f'b{i}.jpg', JPEG + bytes([i]), ocr=False)
        a, b, c = ocr_activ()
        with a, b, c:
            r = self.client.post('/dosar/documente/ocr/', follow=True)
            self.assertIn('8 documente puse la citit', flash_text(r))
            self.assertEqual(DocumentContabil.objects.filter(procesare='coada').count(), 8)
            sd.proceseaza_coada()
        self.assertEqual(DocumentContabil.objects.filter(citit_ocr=True).count(), 8)

    def test_lista_arata_butonul_si_chipul_ocr(self):
        from apps.firme.test_helpers import inertia_page

        a, b, c = ocr_activ()
        with a, b, c:
            sd.creeaza(self.f, 'bon.jpg', JPEG)
        sd.creeaza(self.f, 'alta.jpg', JPEG + b'2', ocr=False)
        pagina = self.client.get('/dosar/documente/')
        props = inertia_page(pagina)['props']
        self.assertEqual(props['stat']['incomplete'], 1)
        self.assertTrue(any(i['citit_ocr'] for i in props['items']))

    def test_izolare_ocr_intre_firme(self):
        alta = Firma.objects.create(denumire='Alta', cif='90909090', platitor_tva=False, adresa='S', oras='A', judet='RO-AR')
        d = sd.creeaza(alta, 'x.jpg', JPEG, ocr=False)
        self.assertEqual(self.client.post(f'/dosar/documente/{d.pk}/ocr/').status_code, 404)


class IbanOcrTests(TestCase):
    def test_validare_si_reparare(self):
        bun = 'RO28BTRLRONCRT0CW5866701'
        self.assertTrue(extragere.iban_valid(bun))
        self.assertFalse(extragere.iban_valid('RO28BTRLRONCRTOCW5866701'))
        self.assertEqual(extragere.repara_iban('RO28BTRLRONCRTOCW5866701'), bun)             # O citit în loc de 0
        self.assertEqual(extragere.repara_iban('RO51INGB000100000OO18827'), 'RO51INGB0001000000018827')   # două erori
        self.assertEqual(extragere.repara_iban(bun), bun)                                   # deja valid
        self.assertEqual(extragere.repara_iban('RO28BTRLRONCRTXXW5866701'), 'RO28BTRLRONCRTXXW5866701')   # fără corecție sigură

    def test_extragerea_intoarce_iban_corectat_din_text_ocr(self):
        text = 'Factura nr. 5' + chr(10) + 'IBAN: RO28 BTRL RONC RTOC W586 6701' + chr(10) + 'Total de plata 10,00 RON'
        d = extragere.extrage_din_text(text)
        self.assertEqual(d['iban'], 'RO28BTRLRONCRT0CW5866701')
