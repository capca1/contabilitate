"""Data efectuării vs. data decontării: plata din 30.09 decontată pe 02.10 aparține lunii septembrie în dosar."""
import datetime as dt
import importlib
import io
import shutil
import tempfile
import zipfile
from decimal import Decimal

from django.apps import apps as registru
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from apps.dosar.models import DocumentContabil
from apps.dosar.services import export, lipsuri
from apps.firme.models import Firma

from .models import ContBancar, ImportExtras, Potrivire, TranzactieBancara
from .services import citire, extras_pdf as ep, importer, mapare as mp

MEDIA = tempfile.mkdtemp(prefix='media_test_')
IBAN = 'RO17REVO0000392968859464'
SEP, OCT = dt.date(2026, 9, 1), dt.date(2026, 10, 1)
CSV = (
    'Date started (UTC),Date completed (UTC),ID,Type,State,Description,Amount,Payment currency,Balance,'
    'International account number\n'
    f'2026-09-30,2026-10-02,id-1,CARD_PAYMENT,COMPLETED,Municipiul Arad,-391.00,RON,100.00,{IBAN}\n'
    f'2026-09-20,2026-09-20,id-2,CARD_PAYMENT,COMPLETED,Alt comerciant,-10.00,RON,491.00,{IBAN}\n'
)


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)


def firma():
    return Firma.objects.create(denumire='Test SRL', cif='80808080', platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


def importa(f):
    tabel = citire.citeste(CSV.encode(), 'rev.csv')
    imp = ImportExtras.objects.create(firma=f, nume_original='rev.csv', hash_fisier=importer.hash_continut(CSV.encode()))
    return importer.importa(imp, tabel, mp.ghiceste(tabel.antet), None)


class ImportTests(TestCase):
    def test_mapare_separa_efectuarea_de_decontare(self):
        antet = citire.citeste(CSV.encode(), 'rev.csv').antet
        m = mp.ghiceste(antet)
        self.assertEqual((antet[m['data']], antet[m['data_efectuarii']]), ('Date completed (UTC)', 'Date started (UTC)'))

    def test_importul_pastreaza_ambele_date(self):
        importa(firma())
        t = TranzactieBancara.objects.get(id_extern='id-1')
        self.assertEqual((t.data, t.data_efectuarii, t.data_contabila, t.luna_diferita), (dt.date(2026, 10, 2), dt.date(2026, 9, 30),
                                                                                             dt.date(2026, 9, 30), True))
        zi = TranzactieBancara.objects.get(id_extern='id-2')                         # aceeași zi: fără dată de efectuare
        self.assertEqual((zi.data_efectuarii, zi.data_contabila, zi.luna_diferita), (None, dt.date(2026, 9, 20), False))

    def test_reimportul_nu_duplica(self):
        f = firma()
        importa(f)
        tabel = citire.citeste(CSV.encode(), 'rev.csv')
        imp = ImportExtras.objects.create(firma=f, nume_original='rev2.csv', hash_fisier='altul')
        r = importer.importa(imp, tabel, mp.ghiceste(tabel.antet), None)
        self.assertEqual((r['noi'], r['duplicate']), (0, 2))


@override_settings(MEDIA_ROOT=MEDIA)
class RecalculareSiLuniTests(TestCase):
    def setUp(self):
        self.f = firma()
        importa(self.f)
        self.t = TranzactieBancara.objects.get(id_extern='id-1')
        self.cont = ContBancar.objects.get()

    def test_migrarea_recalculeaza_fara_sa_piarda_legaturile(self):
        d = DocumentContabil(firma=self.f, luna=SEP, nume_original='bon.jpg', partener='Municipiul Arad', suma=Decimal('391'))
        d.fisier.save('bon.jpg', ContentFile(b'x'), save=False)
        d.save()
        p = Potrivire.objects.create(tranzactie=self.t, document_contabil=d, suma=Decimal('391'), confirmata=True)
        TranzactieBancara.objects.update(data_efectuarii=None)                         # starea de dinainte de migrare
        migrare = importlib.import_module('apps.banca.migrations.0008_recalculeaza_data_efectuarii')
        migrare.recalculeaza(registru, None)
        self.t.refresh_from_db()
        self.assertEqual((self.t.data, self.t.data_efectuarii), (dt.date(2026, 10, 2), dt.date(2026, 9, 30)))
        self.assertEqual(Potrivire.objects.get(pk=p.pk).document_contabil_id, d.pk)      # legătura rămâne
        self.assertEqual(TranzactieBancara.objects.get(pk=self.t.pk).stare, self.t.stare)
        migrare.recalculeaza(registru, None)                                              # idempotentă
        self.assertEqual(TranzactieBancara.objects.filter(data_efectuarii__isnull=False).count(), 1)

    def test_plata_fara_document_apartine_lunii_efectuarii(self):
        chei = lambda luna: [l['cheie'] for l in lipsuri.analizeaza(self.f, luna)['lipsuri']]
        self.assertIn('banca_fara_document', chei(SEP))             # 391 lei: efectuată în septembrie
        detaliu = next(l for l in lipsuri.analizeaza(self.f, SEP)['lipsuri'] if l['cheie'] == 'banca_fara_document')
        self.assertIn('401.00', detaliu['detaliu'])          # 391 (efectuată 30.09) + 10 (20.09)
        self.assertNotIn('banca_fara_document', chei(OCT))          # în octombrie nu mai e cerută

    def test_documentul_plati_din_septembrie_intra_in_dosarul_din_septembrie(self):
        d = DocumentContabil(firma=self.f, luna=SEP, nume_original='bon.jpg', partener='Municipiul Arad')
        d.fisier.save('bon.jpg', ContentFile(b'x'), save=False)
        d.save()
        Potrivire.objects.create(tranzactie=self.t, document_contabil=d, suma=Decimal('391'), confirmata=True)
        nume = lambda luna: zipfile.ZipFile(io.BytesIO(export.construieste_zip(self.f, luna)['continut'])).namelist()
        self.assertTrue(any(f'id{d.pk}' in n for n in nume(SEP)))
        self.assertFalse(any(f'id{d.pk}' in n for n in nume(OCT)))

    def test_csv_septembrie_include_plata_cu_nota_iar_octombrie_o_pastreaza_pentru_reconciliere(self):
        sep = ep.csv_luna(self.cont, SEP).decode('utf-8-sig')
        self.assertIn('Municipiul Arad', sep)
        self.assertIn('aparține acestei luni contabile', sep)
        octo = ep.csv_luna(self.cont, OCT).decode('utf-8-sig')
        self.assertIn('Municipiul Arad', octo)                                        # decontată în octombrie: rămâne în extras
        self.assertIn('aparține lunii contabile 2026-09', octo)
        self.assertNotIn('Alt comerciant', octo)

    def test_extrasul_pdf_si_verificarea_raman_pe_data_decontarii(self):
        self.assertEqual([t.pk for t in ep.tranzactii_decontate(self.cont, OCT)], [self.t.pk])
        self.assertNotIn(self.t.pk, [t.pk for t in ep.tranzactii_decontate(self.cont, SEP)])
        # cont cu mișcări doar efectuate în lună (decontate în următoarea): apare în CSV, dar nu cere PDF
        TranzactieBancara.objects.exclude(pk=self.t.pk).delete()
        self.assertIn(self.cont, ep.conturi_pentru_dosar(self.f, SEP))
        self.assertNotIn(self.cont, ep.conturi_cu_tranzactii(self.f, SEP))

    def test_filtrul_pe_luna_din_lista_foloseste_luna_contabila(self):
        qs = TranzactieBancara.objects.in_luna_contabila(SEP)
        self.assertEqual(sorted(t.id_extern for t in qs), ['id-1', 'id-2'])
        self.assertEqual([t.id_extern for t in TranzactieBancara.objects.in_luna_contabila(OCT)], [])
