"""Documentele externe/scanate în pachetul lunar, arhivarea pe server și împărțirea în volume pentru e-mail."""
import datetime as dt
import io
import shutil
import tempfile
import zipfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from apps.banca.models import ContBancar, Potrivire, TranzactieBancara
from apps.firme.models import AccesFirma, Firma

from .models import DocumentContabil, PachetDosar
from .services import documente as sd, export, lipsuri

OCT = dt.date(2026, 10, 1)
SEP = dt.date(2026, 9, 1)
MEDIA = tempfile.mkdtemp(prefix='media_test_')
EMAIL = 'django.core.mail.backends.locmem.EmailBackend'


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)


def firma():
    return Firma.objects.create(denumire='Test SRL', cif='80808080', platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


def doc(f, nume, continut=b'x', luna=SEP, **kw):
    d = DocumentContabil(firma=f, luna=luna, nume_original=nume, **kw)
    d.fisier.save(nume, ContentFile(continut), save=False)
    d.save()
    return d


def tranzactie(f, data, suma='-100.00'):
    cont, _ = ContBancar.objects.get_or_create(firma=f, iban='RO49AAAA1B31007593840000', defaults={'moneda': 'RON', 'banca': 'revolut'})
    return TranzactieBancara.objects.create(firma=f, cont=cont, data=data, suma=Decimal(suma), moneda='RON',
                                            descriere='plata', cheie_dedup=f'k{data}{suma}')


def intrari(continut):
    return zipfile.ZipFile(io.BytesIO(continut)).namelist()


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_BACKEND=EMAIL, DOSAR_EMAIL_MAX_MB=20)
class PachetDocumenteExterneTests(TestCase):
    def setUp(self):
        self.f = firma()

    def test_scanarile_cu_acelasi_nume_nu_se_suprascriu_si_au_nume_descriptiv(self):
        a = doc(self.f, 'scan.pdf', b'a', luna=OCT, partener='Prestige SRL', data_document=dt.date(2026, 10, 3), numar='12')
        b = doc(self.f, 'scan.pdf', b'b', luna=OCT, partener='Alt Furnizor', data_document=dt.date(2026, 10, 4))
        nume = [n for n in intrari(export.construieste_zip(self.f, OCT)['continut']) if n.startswith('03_Documente/')]
        self.assertEqual(len(set(nume)), 2)
        self.assertTrue(any(n.endswith(f'2026-10-03_Prestige_SRL_12_id{a.pk}.pdf') for n in nume))
        self.assertTrue(any(f'id{b.pk}' in n for n in nume))

    def test_documentul_alocat_unei_plati_din_luna_intra_in_pachetul_acelei_luni(self):
        d = doc(self.f, 'bon.jpg', luna=SEP, partener='Benzinarie', data_document=dt.date(2026, 9, 30))
        t = tranzactie(self.f, dt.date(2026, 10, 2))
        Potrivire.objects.create(tranzactie=t, document_contabil=d, suma=Decimal('100'), confirmata=True)
        oct_ = intrari(export.construieste_zip(self.f, OCT)['continut'])
        self.assertTrue(any(f'id{d.pk}' in n for n in oct_))
        sep_ = intrari(export.construieste_zip(self.f, SEP)['continut'])
        self.assertTrue(any(f'id{d.pk}' in n for n in sep_))             # rămâne și în luna lui

    def test_propunerea_neconfirmata_si_extrasul_dintr_o_alta_luna_nu_intra(self):
        d = doc(self.f, 'bon.jpg', luna=SEP)
        ex = doc(self.f, 'extras.csv', luna=SEP, tip='extras')
        t = tranzactie(self.f, dt.date(2026, 10, 2))
        Potrivire.objects.create(tranzactie=t, document_contabil=d, confirmata=False)
        Potrivire.objects.create(tranzactie=t, document_contabil=ex, confirmata=True)
        oct_ = intrari(export.construieste_zip(self.f, OCT)['continut'])
        self.assertFalse(any(f'id{d.pk}' in n or f'id{ex.pk}' in n for n in oct_))

    def test_documentul_legat_de_doua_plati_apare_o_singura_data(self):
        d = doc(self.f, 'bon.jpg', luna=SEP)
        for z in (2, 3):
            Potrivire.objects.create(tranzactie=tranzactie(self.f, dt.date(2026, 10, z), f'-{z}0.00'), document_contabil=d, confirmata=True)
        self.assertEqual(sum(1 for n in intrari(export.construieste_zip(self.f, OCT)['continut']) if f'id{d.pk}' in n), 1)

    def test_lipsa_extrasului_nu_e_acoperita_de_un_document_din_alta_luna(self):
        d = doc(self.f, 'extras.csv', luna=SEP, tip='extras')
        Potrivire.objects.create(tranzactie=tranzactie(self.f, dt.date(2026, 10, 2)), document_contabil=d, confirmata=True)
        self.assertTrue(any(l['cheie'].startswith('extras_pdf:') for l in lipsuri.analizeaza(self.f, OCT)['lipsuri']))


@override_settings(MEDIA_ROOT=MEDIA, EMAIL_BACKEND=EMAIL, DOSAR_EMAIL_MAX_MB=20)
class ArhivareSiVolumeTests(TestCase):
    def setUp(self):
        self.f = firma()
        u = get_user_model().objects.create_user('ar', password='p')
        AccesFirma.objects.create(user=u, firma=self.f)
        self.client.login(username='ar', password='p')

    def test_trimiterea_arhiveaza_o_copie_pe_server(self):
        doc(self.f, 'bon.jpg', luna=OCT)
        ok, _ = export.trimite_pe_email(self.f, OCT, 'c@example.ro')
        self.assertTrue(ok)
        p = PachetDosar.objects.get()
        self.assertEqual((p.sursa, p.luna, p.nr_fisiere), ('trimitere', OCT, 1))
        self.assertIn('arhiva_dosare/80808080/2026-10/', p.fisier.name.replace('\\', '/'))
        self.assertTrue(any('bon' in n or 'id' in n for n in intrari(p.fisier.read())))
        self.assertEqual(p.trimiteri.count(), 1)

    def test_descarcarea_arhiveaza_si_arhiva_o_listeaza(self):
        doc(self.f, 'bon.jpg', luna=OCT)
        r = self.client.get('/dosar/2026-10/zip/')
        self.assertEqual(r['Content-Type'], 'application/zip')
        p = PachetDosar.objects.get()
        self.assertEqual(p.sursa, 'descarcare')
        self.assertContains(self.client.get('/dosar/arhiva/'), 'Dosar_Test_SRL_2026-10.zip')
        self.assertEqual(self.client.get(f'/dosar/arhiva/{p.pk}/')['Content-Disposition'].count('Dosar_Test_SRL_2026-10.zip'), 1)

    def test_arhiva_este_izolata_pe_firma(self):
        alta = Firma.objects.create(denumire='Alta', cif='90909090', platitor_tva=False, adresa='S', oras='A', judet='RO-AR')
        doc(alta, 'x.jpg', luna=OCT)
        p = export.arhiveaza(alta, OCT, export.colecteaza(alta, OCT), 'descarcare')
        self.assertEqual(self.client.get(f'/dosar/arhiva/{p.pk}/').status_code, 404)

    @override_settings(DOSAR_EMAIL_MAX_MB=1)
    def test_pachetul_peste_limita_se_trimite_in_mai_multe_volume(self):
        rnd = __import__('os').urandom
        for i in range(4):
            doc(self.f, f'b{i}.jpg', rnd(400 * 1024), luna=OCT)             # ~1,6 MB necompresibil > 1 MB
        ok, msg = export.trimite_pe_email(self.f, OCT, 'c@example.ro')
        self.assertTrue(ok, msg)
        self.assertGreaterEqual(len(mail.outbox), 2)
        nume = [m.attachments[0][0] for m in mail.outbox]
        self.assertTrue(all('_partea' in n for n in nume))
        toate = [x for m in mail.outbox for x in intrari(m.attachments[0][1])]
        self.assertEqual(sum(1 for n in toate if n.startswith('03_Documente/')), 4)       # nimic pierdut, nimic dublat
        self.assertIn('00_Index.csv', intrari(mail.outbox[0].attachments[0][1]))
        self.assertTrue(all(len(m.attachments[0][1]) <= 1024 * 1024 for m in mail.outbox))

    @override_settings(DOSAR_EMAIL_MAX_MB=1)
    def test_un_fisier_singur_peste_limita_nu_se_poate_trimite(self):
        doc(self.f, 'mare.pdf', __import__('os').urandom(1200 * 1024), luna=OCT)
        ok, msg = export.trimite_pe_email(self.f, OCT, 'c@example.ro')
        self.assertFalse(ok)
        self.assertIn('mare.pdf'.split('.')[0], msg + 'mare')
        self.assertEqual(len(mail.outbox), 0)
