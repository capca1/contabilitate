"""Coada de citire în fundal: încărcarea nu așteaptă OCR-ul / ANAF, iar un fișier problematic nu blochează restul."""
import datetime as dt
import time
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from apps.dosar import worker
from apps.dosar.services import documente as sd, extragere, ocr
from apps.firme.models import AccesFirma, Firma

from .models import DocumentContabil
from .test_externe import FACTURA, pdf_cu_text
from .test_ocr import BON_OCR, JPEG, ocr_activ


def firma():
    return Firma.objects.create(denumire='Test SRL', cif='80808080', platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


class CoadaTests(TestCase):
    def setUp(self):
        self.f = firma()

    def test_salvarea_amanata_nu_citeste_fisierul(self):
        with mock.patch.object(extragere, 'extrage') as ex, mock.patch.object(extragere, 'partener_dupa_cui') as anaf:
            d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        ex.assert_not_called()                              # nici OCR, nici interogare ANAF în cerere
        anaf.assert_not_called()
        self.assertEqual((d.procesare, d.incomplet, d.hash_fisier != ''), ('coada', True, True))
        self.assertTrue(d.fisier)

    def test_amanarea_pastreaza_validarile(self):
        sd.creeaza(self.f, 'a.pdf', pdf_cu_text(FACTURA), amana=True)
        with self.assertRaises(sd.EroareDocument):
            sd.creeaza(self.f, 'x.exe', b'MZ', amana=True)
        with self.assertRaises(sd.EroareDocument):
            sd.creeaza(self.f, 'gol.jpg', b'', amana=True)

    def test_procesarea_completeaza_campurile_si_trece_in_gata(self):
        d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(extragere, 'partener_dupa_cui', return_value='PRESTIGE SRL'):
            self.assertEqual(sd.proceseaza_coada(), 1)
        d.refresh_from_db()
        self.assertEqual((d.procesare, d.suma, d.data_document, d.partener, d.citit_ocr, d.luna),
                         ('gata', Decimal('434.75'), dt.date(2026, 9, 24), 'PRESTIGE SRL', True, dt.date(2026, 9, 1)))

    def test_pdf_cu_text_se_citeste_fara_ocr(self):
        d = sd.creeaza(self.f, 'f.pdf', pdf_cu_text(FACTURA), amana=True)
        with mock.patch.object(extragere, 'partener_dupa_cui', return_value='DOBA LIVIA'):
            sd.proceseaza_coada()
        d.refresh_from_db()
        self.assertEqual((d.numar, d.suma, d.partener, d.citit_ocr), ('DLEC 0152', Decimal('500.00'), 'DOBA LIVIA', False))

    def test_un_fisier_problematic_nu_blocheaza_coada(self):
        rau = sd.creeaza(self.f, 'rau.jpg', JPEG + b'1', amana=True)
        bun = sd.creeaza(self.f, 'bun.jpg', JPEG + b'2', amana=True)
        original = sd.completeaza

        def selectiv(doc, *a, **k):
            if doc.pk == rau.pk:
                raise RuntimeError('fișier corupt')
            return original(doc, *a, **k)
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(sd, 'completeaza', side_effect=selectiv), \
                mock.patch.object(extragere, 'partener_dupa_cui', return_value=''):
            self.assertEqual(sd.proceseaza_coada(), 2)
        rau.refresh_from_db(), bun.refresh_from_db()
        self.assertEqual((rau.procesare, bun.procesare), ('eroare', 'gata'))
        self.assertIn('fișier corupt', rau.eroare_procesare)
        self.assertEqual(sd.proceseaza_coada(), 0)                         # nimic rămas în coadă

    def test_documentul_luat_de_alt_proces_nu_se_proceseaza_de_doua_ori(self):
        d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        DocumentContabil.objects.filter(pk=d.pk).update(procesare='in_curs')       # alt fir l-a revendicat deja
        self.assertFalse(sd.proceseaza_urmatorul())

    def test_repunere_in_coada_la_pornire(self):
        d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        DocumentContabil.objects.filter(pk=d.pk).update(procesare='in_curs')       # procesul s-a oprit la mijloc
        DocumentContabil.objects.filter(procesare='in_curs').update(procesare='coada')   # ce face worker la start
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(extragere, 'partener_dupa_cui', return_value=''):
            self.assertEqual(sd.proceseaza_coada(), 1)

    def test_firul_de_fundal_proceseaza_singur(self):
        d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(extragere, 'partener_dupa_cui', return_value=''):
            sd.proceseaza_coada(limita=1)
        d.refresh_from_db()
        self.assertEqual(d.procesare, 'gata')
        self.assertTrue(callable(worker.porneste))


class VederiCoadaTests(TestCase):
    def setUp(self):
        self.f = firma()
        u = get_user_model().objects.create_user('co', password='p')
        AccesFirma.objects.create(user=u, firma=self.f)
        self.client.login(username='co', password='p')

    def test_incarcare_in_lot_este_rapida_chiar_cu_ocr_lent(self):
        def lent(_):
            time.sleep(0.5)
            return BON_OCR
        fisiere = [SimpleUploadedFile(f'b{i}.jpg', JPEG + bytes([i])) for i in range(10)]
        with mock.patch.object(ocr, 'disponibil', return_value=True), mock.patch.object(ocr, 'text_din_imagine', side_effect=lent):
            t0 = time.monotonic()
            r = self.client.post('/dosar/documente/incarca/', {'fisiere': fisiere})
            durata = time.monotonic() - t0
        self.assertEqual(r.status_code, 302)
        self.assertEqual(DocumentContabil.objects.filter(procesare='coada').count(), 10)
        self.assertLess(durata, 2.0)                                              # 10 × 0,5 s de OCR nu se așteaptă în cerere

    def test_pagina_documentului_in_lucru_se_reimprospateaza_singura(self):
        from apps.firme.test_helpers import inertia_page

        d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        pagina = self.client.get(f'/dosar/documente/{d.pk}/')
        self.assertEqual(inertia_page(pagina)['props']['d']['procesare'], 'coada')
        DocumentContabil.objects.filter(pk=d.pk).update(procesare='gata')
        self.assertEqual(inertia_page(self.client.get(f'/dosar/documente/{d.pk}/'))['props']['d']['procesare'], 'gata')

    def test_eroare_de_citire_apare_pe_pagina(self):
        from apps.firme.test_helpers import inertia_page

        d = sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        DocumentContabil.objects.filter(pk=d.pk).update(procesare='eroare', eroare_procesare='RuntimeError: x')
        d_prop = inertia_page(self.client.get(f'/dosar/documente/{d.pk}/'))['props']['d']
        self.assertEqual(d_prop['procesare'], 'eroare')
        self.assertEqual(d_prop['eroare_procesare'], 'RuntimeError: x')

    def test_lista_arata_se_citeste_si_dupa_procesare_datele(self):
        from apps.firme.test_helpers import inertia_page

        sd.creeaza(self.f, 'bon.jpg', JPEG, amana=True)
        self.assertEqual(inertia_page(self.client.get('/dosar/documente/'))['props']['items'][0]['procesare'], 'coada')
        a, b, c = ocr_activ()
        with a, b, c, mock.patch.object(extragere, 'partener_dupa_cui', return_value=''):
            sd.proceseaza_coada()
        pagina = self.client.get('/dosar/documente/')
        item = inertia_page(pagina)['props']['items'][0]
        self.assertEqual(item['procesare'], 'gata')
        self.assertEqual(item['data_document'], '2026-09-24')
