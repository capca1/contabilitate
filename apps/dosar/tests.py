import datetime as dt
import io
import zipfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from apps.efactura.models import DocumentSPV
from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.firme.models import AccesFirma, Firma

from .models import DocumentContabil, Justificare, Recurenta, TrimitereDosar
from .services import auto, export, lipsuri

OCT = dt.date(2026, 10, 1)


def firma(cif='12345678', **kw):
    return Firma.objects.create(
        denumire='Test SRL', cif=cif, platitor_tva=False, adresa='Str. 1', oras='Arad', judet='RO-AR',
        email_contabil=kw.pop('email_contabil', ''), **kw)


def factura_emisa(f, zi=12, stare='ok', mediu='prod'):
    c, _ = Client.objects.get_or_create(firma=f, cif='87654321', defaults=dict(
        denumire='Client SA', adresa='Str. C', oras='Cluj', judet='RO-CJ'))
    s, _ = SerieFactura.objects.get_or_create(firma=f, serie='TST')
    fa = Factura.objects.create(firma=f, client=c, serie=s, data_emitere=dt.date(2026, 10, zi))
    LinieFactura.objects.create(factura=fa, denumire='Servicii', pret_unitar=Decimal('100'), cota_tva=Decimal('0'))
    fa.emite()
    fa.stare_anaf, fa.mediu_trimitere = stare, mediu
    fa.save()
    return fa


def extras(f, luna=OCT):
    return DocumentContabil.objects.create(
        firma=f, luna=luna, tip='extras', fisier=ContentFile(b'data;suma\n', name='extras.csv'), nume_original='extras.csv')


class LipsuriTests(TestCase):
    def test_lipseste_extrasul(self):
        f = firma()
        a = lipsuri.analizeaza(f, OCT)
        self.assertEqual([l['cheie'] for l in a['lipsuri']], ['extras'])
        self.assertFalse(a['complet'])

    def test_complet_cu_extras_si_factura_validata(self):
        f = firma()
        extras(f)
        factura_emisa(f)
        self.assertTrue(lipsuri.analizeaza(f, OCT)['complet'])

    def test_factura_netrimisa_este_atentie(self):
        f = firma()
        extras(f)
        factura_emisa(f, stare='netrimisa')
        a = lipsuri.analizeaza(f, OCT)
        self.assertEqual([l['gravitate'] for l in a['lipsuri']], ['atentie'])
        self.assertFalse(a['complet'])

    def test_facturile_din_mediul_test_nu_intra_in_dosar(self):
        f = firma()
        factura_emisa(f, mediu='test')
        self.assertEqual(len(lipsuri.analizeaza(f, OCT)['emise']), 0)

    def test_recurenta_acoperita_de_factura_primita(self):
        f = firma()
        extras(f)
        rec = Recurenta.objects.create(firma=f, partener='Digi', cif='')
        self.assertEqual([l['cheie'] for l in lipsuri.analizeaza(f, OCT)['lipsuri']], [f'rec:{rec.pk}'])
        DocumentSPV.objects.create(firma=f, id_anaf='1', tip='FACTURA PRIMITA', stare='parsat',
                                   furnizor_nume='Digi Romania S.A.', data_emitere=dt.date(2026, 10, 6))
        self.assertTrue(lipsuri.analizeaza(f, OCT)['complet'])

    def test_justificare_scoate_lipsa(self):
        f = firma()
        Justificare.objects.create(firma=f, luna=OCT, cheie='extras', motiv='cont inactiv')
        a = lipsuri.analizeaza(f, OCT)
        self.assertTrue(a['complet'])
        self.assertTrue(a['lipsuri'][0]['justificata'])


class ExportTests(TestCase):
    def test_zip_are_foldere_index_si_lipsuri(self):
        f = firma()
        extras(f)
        factura_emisa(f)
        p = export.construieste_zip(f, OCT)
        nume = zipfile.ZipFile(io.BytesIO(p['continut'])).namelist()
        self.assertIn('00_Index.csv', nume)
        self.assertIn('00_Lipsuri.txt', nume)
        self.assertTrue(any(n.startswith('01_Facturi_emise/TST0001') and n.endswith('.pdf') for n in nume), nume)
        self.assertTrue(any(n.startswith('03_Documente/') for n in nume), nume)
        self.assertEqual(p['nr_lipsuri'], 0)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', DOSAR_EMAIL_MAX_MB=20)
    def test_trimitere_email_cu_atasament(self):
        f = firma()
        extras(f)
        ok, msg = export.trimite_pe_email(f, OCT, 'contabil@example.ro', 'Salut')
        self.assertTrue(ok, msg)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['contabil@example.ro'])
        self.assertTrue(mail.outbox[0].attachments[0][0].endswith('.zip'))
        self.assertTrue(TrimitereDosar.objects.get().ok)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', DOSAR_EMAIL_MAX_MB=0)
    def test_pachet_prea_mare_nu_se_trimite(self):
        f = firma()
        extras(f)
        ok, msg = export.trimite_pe_email(f, OCT, 'contabil@example.ro')
        self.assertFalse(ok)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn('limita', msg)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class TrimitereAutomataTests(TestCase):
    AZI = dt.date(2026, 11, 3)          # octombrie e încheiat

    def test_trimite_cand_complet_si_doar_o_data(self):
        f = firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        extras(f)
        factura_emisa(f)
        r = auto.ruleaza(self.AZI)
        self.assertEqual([x['actiune'] for x in r if x['luna'] == '2026-10'], ['trimis'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(TrimitereDosar.objects.get().automat)
        auto.ruleaza(self.AZI)                        # a doua rulare: nimic nou
        self.assertEqual(len(mail.outbox), 1)

    def test_nu_trimite_cand_lipseste_ceva(self):
        f = firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        factura_emisa(f)                              # fără extras
        r = auto.ruleaza(self.AZI)
        self.assertEqual([x['actiune'] for x in r], ['asteapta'])
        self.assertEqual(len(mail.outbox), 0)

    def test_dezactivat_sau_fara_email_nu_trimite(self):
        for i, kw in enumerate(({'dosar_trimitere_automata': False, 'email_contabil': 'c@example.ro'},
                                {'dosar_trimitere_automata': True, 'email_contabil': ''})):
            f = firma(cif=f'3000000{i}', **kw)
            extras(f)
            factura_emisa(f)
            self.assertEqual(auto.ruleaza(self.AZI), [])
        self.assertEqual(len(mail.outbox), 0)

    def test_trimiterea_manuala_reusita_catre_contabil_opreste_trimiterea_automata(self):
        f = firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        extras(f)
        factura_emisa(f)
        ok, _ = export.trimite_pe_email(f, dt.date(2026, 10, 1), 'C@Example.ro')          # manual, aceeași adresă (altă scriere)
        self.assertTrue(ok)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual([x for x in auto.ruleaza(self.AZI) if x['luna'] == '2026-10'], [])
        self.assertEqual(len(mail.outbox), 1)                                          # fără duplicat

    def test_proba_trimisa_altcuiva_sau_esuata_nu_opreste_trimiterea_automata(self):
        f = firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        extras(f)
        factura_emisa(f)
        export.trimite_pe_email(f, dt.date(2026, 10, 1), 'proprietar@example.ro')        # test către proprietar
        TrimitereDosar.objects.create(firma=f, luna=dt.date(2026, 10, 1), catre='c@example.ro', ok=False, eroare='x')
        self.assertEqual(len(mail.outbox), 1)
        r = auto.ruleaza(self.AZI)
        self.assertEqual([x['actiune'] for x in r if x['luna'] == '2026-10'], ['trimis'])
        self.assertEqual(len(mail.outbox), 2)

    def test_luna_curenta_nu_se_trimite(self):
        f = firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        extras(f)
        factura_emisa(f)
        self.assertEqual(auto.ruleaza(dt.date(2026, 10, 20)), [])     # octombrie nu s-a încheiat
        self.assertEqual(len(mail.outbox), 0)

    def test_luna_fara_activitate_se_ignora(self):
        firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        self.assertEqual(auto.ruleaza(self.AZI), [])


class ViewsTests(TestCase):
    def setUp(self):
        self.u = get_user_model().objects.create_user('u', password='p')
        self.f = firma('11111111')
        AccesFirma.objects.create(user=self.u, firma=self.f)
        self.client.login(username='u', password='p')

    def test_pagina_dosar(self):
        r = self.client.get('/dosar/2026-10/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Extrasul de cont al lunii')

    def test_incarcare_si_setari(self):
        up = ContentFile(b'%PDF-1.4 x', name='bon.pdf')
        r = self.client.post('/dosar/2026-10/incarca/', {'fisiere': up, 'tip': 'chitanta', 'partener': 'Shop'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(DocumentContabil.objects.get().tip, 'chitanta')
        self.client.post('/dosar/2026-10/setari/', {'email_contabil': 'c@example.ro', 'dosar_trimitere_automata': 'on'})
        self.f.refresh_from_db()
        self.assertTrue(self.f.dosar_trimitere_automata)
        self.assertEqual(self.f.email_contabil, 'c@example.ro')

    def test_trimiterea_automata_cere_email(self):
        self.client.post('/dosar/2026-10/setari/', {'email_contabil': '', 'dosar_trimitere_automata': 'on'})
        self.f.refresh_from_db()
        self.assertFalse(self.f.dosar_trimitere_automata)

    def test_izolare_intre_firme(self):
        alta = firma('22222222')
        doc = extras(alta)
        self.assertEqual(self.client.get(f'/dosar/document/{doc.pk}/descarca/').status_code, 404)
        self.assertEqual(self.client.post(f'/dosar/document/{doc.pk}/sterge/').status_code, 404)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend', DEBUG=False)
class EmailNeconfiguratTests(TestCase):
    def test_nu_marcheaza_trimis_fara_server(self):
        f = firma(email_contabil='c@example.ro', dosar_trimitere_automata=True)
        extras(f)
        ok, msg = export.trimite_pe_email(f, OCT, 'c@example.ro', automat=True)
        self.assertFalse(ok)
        self.assertIn('EMAIL_HOST', msg)
        self.assertFalse(TrimitereDosar.objects.filter(ok=True).exists())
