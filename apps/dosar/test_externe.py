"""Documente externe: extragere din PDF/XML, încărcare, potrivire cu plățile (în ambele sensuri)."""
import datetime as dt
import io
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from apps.banca.models import ContBancar, Potrivire, TranzactieBancara
from apps.banca.services import alocare, potrivire
from apps.dosar.services import documente as sd, extragere
from apps.firme.models import AccesFirma, Firma

from .models import DocumentContabil

DOBA_IBAN = 'RO28BTRLRONCRT0CW5866701'
FIRMA_CIF = '80808080'


def pdf_cu_text(linii) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for l in linii:
        c.drawString(50, y, l)
        y -= 18
    c.save()
    return buf.getvalue()


FACTURA = [
    'FACTURA FISCALA', 'Serie DLEC Nr. 0152', 'Data emiterii: 02.10.2026',
    'Furnizor: DOBA LIVIA - EXPERT CONTABIL    CUI: RO 15458395', f'Client: Test SRL    CUI: {FIRMA_CIF}',
    f'IBAN: {DOBA_IBAN}', 'Total fara TVA 500,00', 'Total de plata 500,00 RON']


def firma(cif=FIRMA_CIF):
    return Firma.objects.create(denumire='Test SRL', cif=cif, platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


class ExtragereTests(TestCase):
    def test_factura_pdf(self):
        d = extragere.extrage(pdf_cu_text(FACTURA), 'f.pdf', cif_propriu=FIRMA_CIF)
        self.assertEqual((d['numar'], d['data'], d['suma'], d['moneda']), ('DLEC 0152', dt.date(2026, 10, 2), Decimal('500.00'), 'RON'))
        self.assertEqual((d['cui'], d['iban'], d['tip']), ('15458395', DOBA_IBAN, 'factura_primita'))      # CUI-ul propriu e exclus

    def test_bon_cu_total_si_data_iso(self):
        d = extragere.extrage(pdf_cu_text(['BON FISCAL', 'CUI 12345678', 'Total 1.234,56 RON', 'Data 2026-09-24']), 'b.pdf')
        self.assertEqual((d['suma'], d['data'], d['tip']), (Decimal('1234.56'), dt.date(2026, 9, 24), 'chitanta'))

    def test_ultimul_total_final_castiga_si_eur(self):
        d = extragere.extrage(pdf_cu_text(['Invoice nr. A-77', 'Total 100,00 EUR', 'Total de plata 119,00 EUR']), 'i.pdf')
        self.assertEqual((d['suma'], d['moneda'], d['numar']), (Decimal('119.00'), 'EUR', 'A-77'))

    def test_poza_si_pdf_fara_text_dau_rezultat_gol(self):
        self.assertEqual(extragere.extrage(b'\xff\xd8\xff', 'poza.jpg'), {})
        self.assertIsNone(extragere.extrage(pdf_cu_text([]), 'gol.pdf')['suma'])

    def test_xml_ubl(self):
        xml = (b'<?xml version="1.0"?><Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" '
               b'xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2" '
               b'xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">'
               b'<cbc:ID>FDB26 1</cbc:ID><cbc:IssueDate>2026-10-06</cbc:IssueDate><cbc:DocumentCurrencyCode>RON</cbc:DocumentCurrencyCode>'
               b'<cac:AccountingSupplierParty><cac:Party><cac:PartyTaxScheme><cbc:CompanyID>RO111</cbc:CompanyID></cac:PartyTaxScheme>'
               b'<cac:PartyLegalEntity><cbc:RegistrationName>DIGI SA</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>'
               b'<cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount currencyID="RON">100.00</cbc:TaxExclusiveAmount>'
               b'<cbc:TaxInclusiveAmount currencyID="RON">121.00</cbc:TaxInclusiveAmount><cbc:PayableAmount currencyID="RON">121.00</cbc:PayableAmount>'
               b'</cac:LegalMonetaryTotal></Invoice>')
        d = extragere.extrage(xml, 'e.xml')
        self.assertEqual((d['numar'], d['suma'], d['partener']), ('FDB26 1', Decimal('121.00'), 'DIGI SA'))


class CreareDocumentTests(TestCase):
    def setUp(self):
        self.f = firma()

    def test_creare_din_pdf_cu_partener_din_anaf(self):
        with mock.patch.object(extragere, 'partener_dupa_cui', return_value='DOBA LIVIA -EXPERT CONTABIL'):
            d = sd.creeaza(self.f, 'factura.pdf', pdf_cu_text(FACTURA))
        self.assertEqual((d.numar, d.suma, d.partener, d.cui_partener, d.luna), ('DLEC 0152', Decimal('500.00'), 'DOBA LIVIA -EXPERT CONTABIL',
                                                                                 '15458395', dt.date(2026, 10, 1)))
        self.assertFalse(d.incomplet)

    def test_poza_se_creeaza_incompleta_cu_valorile_predefinite(self):
        d = sd.creeaza(self.f, 'bon.jpg', b'\xff\xd8\xff\xe0 fake', predefinite={'suma': Decimal('50'), 'partener': 'Shop', 'data': dt.date(2026, 9, 24)})
        self.assertEqual((d.suma, d.partener, d.data_document), (Decimal('50'), 'Shop', dt.date(2026, 9, 24)))
        d2 = sd.creeaza(self.f, 'bon2.jpg', b'\xff\xd8\xff\xe0 altceva')
        self.assertTrue(d2.incomplet)

    def test_duplicat_format_si_dimensiune(self):
        continut = pdf_cu_text(FACTURA)
        sd.creeaza(self.f, 'a.pdf', continut, cauta_partener=False)
        with self.assertRaises(sd.EroareDocument):
            sd.creeaza(self.f, 'a2.pdf', continut, cauta_partener=False)                   # același conținut
        with self.assertRaises(sd.EroareDocument):
            sd.creeaza(self.f, 'x.exe', b'MZ')
        with self.assertRaises(sd.EroareDocument):
            sd.creeaza(self.f, 'gol.pdf', b'')


class _Baza(TestCase):
    def setUp(self):
        self.f = firma()
        self.cont = ContBancar.objects.create(firma=self.f, banca='revolut', iban='RO43REVO0000111122223333')
        self.u = get_user_model().objects.create_user('ex', password='p')
        AccesFirma.objects.create(user=self.u, firma=self.f)
        self.client.login(username='ex', password='p')

    def tr(self, suma, descriere='', contra='', zi=12, **kw):
        return TranzactieBancara.objects.create(
            firma=self.f, cont=self.cont, data=dt.date(2026, 10, zi), suma=Decimal(suma), descriere=descriere, contrapartida=contra,
            cheie_dedup=f'k{TranzactieBancara.objects.count()}', **kw)

    def doc(self, suma, numar='', partener='', cui='', iban='', directie='primit', data=dt.date(2026, 10, 2), tip='factura_primita'):
        n = DocumentContabil.objects.count()
        return DocumentContabil.objects.create(firma=self.f, luna=data.replace(day=1), tip=tip, numar=numar, partener=partener,
                                               cui_partener=cui, suma=Decimal(suma) if suma is not None else None,
                                               data_document=data, directie=directie, nume_original=f'd{n}.pdf', fisier=f'dosar/d{n}.pdf')


class PotrivireDocumentExternTests(_Baza):
    def test_plata_potriveste_documentul_dupa_numar_si_suma(self):
        d = self.doc('500', numar='DLEC 0152', partener='DOBA LIVIA SRL')
        t = self.tr('-500', 'Plata DLEC 0152', contra='DOBA LIVIA')
        cand = potrivire.candidati(t)
        self.assertEqual(cand[0]['obj'], d)
        self.assertGreaterEqual(cand[0]['scor'], 90)
        potrivire.propune([t])
        potrivire.confirma(t.potriviri.get())
        t.refresh_from_db()
        self.assertEqual(t.stare, 'potrivita')

    def test_bonul_fara_numar_se_potriveste_dupa_suma_data_si_nume(self):
        d = self.doc('434.82', partener='Prestige Srl', tip='chitanta', data=dt.date(2026, 9, 24))
        t = self.tr('-434.82', contra='Prestige Srl', zi=24)
        self.assertEqual(potrivire.candidati(t)[0]['obj'], d)

    def test_inversa_documentul_gaseste_plata(self):
        d = self.doc('500', numar='DLEC 0152', partener='DOBA LIVIA', cui='15458395')
        t_bun = self.tr('-500', 'Plata factura DLEC 0152', contra='DOBA LIVIA')
        self.tr('-500', 'Altceva', contra='Alt furnizor', zi=3)                         # aceeași sumă, fără alt indiciu
        self.tr('500', 'Incasare', contra='DOBA LIVIA')                                  # sens greșit
        rez = potrivire.tranzactii_pentru_document(d)
        self.assertEqual([x['t'] for x in rez], [t_bun])
        self.assertGreaterEqual(rez[0]['scor'], 90)

    def test_document_fara_suma_nu_se_potriveste(self):
        self.assertEqual(potrivire.tranzactii_pentru_document(self.doc(None, partener='X')), [])

    def test_documentul_emis_se_potriveste_cu_incasari(self):
        d = self.doc('9000', numar='CAP 0621', partener='PORKPROD SRL', directie='emis')
        t = self.tr('9000', 'FACTURA 0621', contra='PORKPROD SRL')
        self.assertEqual(potrivire.candidati(t)[0]['obj'], d)
        self.assertIn(d, [p['obj'] for p in alocare.pool(t)])
        self.assertNotIn(d, [p['obj'] for p in alocare.pool(self.tr('-9000', contra='PORKPROD SRL'))])    # doar pe sensul lui

    def test_alta_moneda_nu_se_amesteca(self):
        d = self.doc('100', partener='X')
        d.moneda = 'EUR'
        d.save()
        self.assertEqual(potrivire.candidati(self.tr('-100', contra='X')), [])

    def test_plata_partiala_pe_documentul_extern(self):
        d = self.doc('1000', numar='F1', partener='Furnizor Test')
        t = self.tr('-400', 'F1', contra='Furnizor Test')
        alocare.aloca(t, [('contabil', d.pk, Decimal('400'))])
        self.assertEqual(alocare.restant_document(d), Decimal('600'))
        rez = potrivire.tranzactii_pentru_document(d)
        self.assertEqual(rez, [])                                                        # plata e deja alocată


class VederiTests(_Baza):
    def _incarca(self, nume, continut, **extra):
        return self.client.post('/dosar/documente/incarca/', {'fisiere': SimpleUploadedFile(nume, continut), **extra})

    def test_incarcare_pdf_apoi_potrivire_si_asociere(self):
        from apps.firme.test_helpers import inertia_page

        t = self.tr('-500', 'Plata DLEC 0152', contra='DOBA LIVIA -EXPERT CONTABIL')
        with mock.patch.object(extragere, 'partener_dupa_cui', return_value='DOBA LIVIA -EXPERT CONTABIL'):
            r = self._incarca('f.pdf', pdf_cu_text(FACTURA))
            self.assertEqual(DocumentContabil.objects.get().procesare, 'coada')           # salvat instant, citit în fundal
            sd.proceseaza_coada()
        d = DocumentContabil.objects.get()
        self.assertRedirects(r, f'/dosar/documente/{d.pk}/')
        pagina = self.client.get(f'/dosar/documente/{d.pk}/')
        self.assertEqual(len(inertia_page(pagina)['props']['posibile']), 1)
        self.client.post(f'/dosar/documente/{d.pk}/aloca/', {'tranzactie': t.pk})
        t.refresh_from_db()
        self.assertEqual(t.stare, 'potrivita')
        props = inertia_page(self.client.get(f'/dosar/documente/{d.pk}/'))['props']
        self.assertEqual(props['restant'], '0.00')
        self.assertEqual(len(props['alocari']), 1)

    def test_incarcare_multipla_cu_erori_si_incomplete(self):
        from apps.firme.test_helpers import flash_text, inertia_page

        r = self.client.post('/dosar/documente/incarca/', {'fisiere': [
            SimpleUploadedFile('a.pdf', pdf_cu_text(FACTURA)), SimpleUploadedFile('poza.jpg', b'\xff\xd8\xff fake'),
            SimpleUploadedFile('virus.exe', b'MZ')]}, follow=True)
        self.assertEqual(DocumentContabil.objects.count(), 2)
        self.assertIn('format neacceptat', flash_text(r))
        self.assertEqual(inertia_page(r)['props']['stat']['incomplete'], 2)

    def test_completare_manuala_muta_documentul_in_luna_corecta(self):
        self._incarca('poza.jpg', b'\xff\xd8\xff altceva')
        d = DocumentContabil.objects.get()
        self.assertTrue(d.incomplet)
        self.client.post(f'/dosar/documente/{d.pk}/', {'tip': 'chitanta', 'directie': 'primit', 'numar': '77', 'partener': 'Shop',
                                                       'cui_partener': 'RO 1234', 'data_document': '2026-08-15', 'suma': '50.50',
                                                       'moneda': 'RON', 'descriere': ''})
        d.refresh_from_db()
        self.assertEqual((d.suma, d.luna, d.cui_partener, d.incomplet), (Decimal('50.50'), dt.date(2026, 8, 1), '1234', False))

    def test_incarcare_din_pagina_platii_aloca_pe_loc(self):
        t = self.tr('-434.82', contra='Prestige Srl', zi=24)
        r = self.client.post(f'/banca/tranzactii/{t.pk}/incarca-document/', {'fisier': SimpleUploadedFile('bon.jpg', b'\xff\xd8\xff bon')})
        self.assertEqual(r.status_code, 302)
        t.refresh_from_db()
        d = DocumentContabil.objects.get()
        self.assertEqual((t.stare, d.suma, d.partener, d.sursa, d.directie), ('potrivita', Decimal('434.82'), 'Prestige Srl', 'tranzactie', 'primit'))

    def test_incarcare_din_plata_cu_suma_diferita_aloca_partial_si_avertizeaza(self):
        from apps.firme.test_helpers import flash_text

        t = self.tr('-1000', contra='Doba')
        r = self.client.post(f'/banca/tranzactii/{t.pk}/incarca-document/', {'fisier': SimpleUploadedFile('f.pdf', pdf_cu_text(FACTURA))}, follow=True)
        t.refresh_from_db()
        self.assertEqual(t.stare, 'partiala')                                            # factura e de 500, plata de 1000
        self.assertEqual(alocare.nealocat(t), Decimal('500.00'))
        self.assertIn('Verifică documentul', flash_text(r))

    def test_incasare_incarca_document_emis(self):
        t = self.tr('300', contra='Client X')
        self.client.post(f'/banca/tranzactii/{t.pk}/incarca-document/', {'fisier': SimpleUploadedFile('c.jpg', b'\xff\xd8\xff c')})
        self.assertEqual(DocumentContabil.objects.get().directie, 'emis')

    def test_stergere_blocata_daca_e_alocat_si_izolare(self):
        d = self.doc('100', partener='X')
        t = self.tr('-100', contra='X')
        alocare.aloca(t, [('contabil', d.pk, Decimal('100'))])
        self.client.post(f'/dosar/documente/{d.pk}/sterge/')
        self.assertTrue(DocumentContabil.objects.filter(pk=d.pk).exists())
        alta = firma('90909090')
        strain = DocumentContabil.objects.create(firma=alta, luna=dt.date(2026, 10, 1), tip='alt', fisier='x.pdf', nume_original='x.pdf')
        for url in (f'/dosar/documente/{strain.pk}/', f'/dosar/documente/{strain.pk}/fisier/'):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(self.client.post(f'/dosar/documente/{strain.pk}/sterge/').status_code, 404)

    def test_lista_filtre_si_meniu(self):
        from apps.firme.test_helpers import inertia_page

        self.doc('100', partener='Fara Plata Srl')
        self.doc(None, partener='Incomplet Srl')
        pagina = self.client.get('/dosar/documente/')
        page = inertia_page(pagina)
        self.assertEqual(page['component'], 'Dosar/Documente')
        self.assertTrue(any(i['partener'] == 'Fara Plata Srl' for i in page['props']['items']))
        incomp = inertia_page(self.client.get('/dosar/documente/?stare=incomplete'))['props']['items']
        self.assertEqual([i['partener'] for i in incomp], ['Incomplet Srl'])
        fara = inertia_page(self.client.get('/dosar/documente/?stare=fara_plata'))['props']['items']
        self.assertEqual([i['partener'] for i in fara], ['Fara Plata Srl'])
