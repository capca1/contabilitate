"""Alocarea pe sume: o plată pentru mai multe facturi, plăți/încasări parțiale, selecție multiplă."""
import datetime as dt
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.dosar.services import lipsuri
from apps.efactura.models import DocumentSPV
from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.firme.models import AccesFirma, Firma

from .models import ContBancar, Potrivire, TranzactieBancara
from .services import alocare, potrivire

DOBA_IBAN = 'RO28BTRLRONCRT0CW5866701'
CONT_IBAN = 'RO43REVO0000111122223333'


def firma(cif='60606060'):
    return Firma.objects.create(denumire='Test SRL', cif=cif, platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


class _Baza(TestCase):
    def setUp(self):
        self.f = firma()
        self.cont = ContBancar.objects.create(firma=self.f, banca='revolut', iban=CONT_IBAN)

    def tr(self, suma, descriere='Plata facturi la zi', contra='DOBA LIVIA -EXPERT CONTABIL', iban=DOBA_IBAN, zi=12, cui=''):
        return TranzactieBancara.objects.create(
            firma=self.f, cont=self.cont, data=dt.date(2026, 10, zi), suma=Decimal(suma), descriere=descriere,
            contrapartida=contra, iban_contrapartida=iban, cui_contrapartida=cui,
            cheie_dedup=f'k{TranzactieBancara.objects.count()}')

    def doc(self, numar, suma, nume='DOBA LIVIA -EXPERT CONTABIL', iban=DOBA_IBAN, tip='FACTURA PRIMITA'):
        return DocumentSPV.objects.create(
            firma=self.f, id_anaf=f'a{DocumentSPV.objects.count()}', tip=tip, stare='parsat', numar_factura=numar,
            furnizor_nume=nume, iban_furnizor=iban, furnizor_cif='15458395', valoare_totala=Decimal(suma), moneda='RON',
            beneficiar_nume=nume, beneficiar_cif='15458395')


class CombinatiiTests(_Baza):
    def test_plata_de_4500_acopera_doua_facturi(self):
        a, b = self.doc('DLEC 0147', '4000.00'), self.doc('DLEC 0152', '500.00')
        self.doc('DLEC 0160', '777.00')                                  # nu face parte din combinație
        t = self.tr('-4500.00')
        combos = potrivire.combinatii(t)
        self.assertEqual(len(combos), 1)
        self.assertEqual({p['obj'] for p in combos[0]}, {a, b})

    def test_propunere_de_combinatie_se_confirma_impreuna(self):
        a, b = self.doc('DLEC 0147', '4000.00'), self.doc('DLEC 0152', '500.00')
        t = self.tr('-4500.00')
        potrivire.propune([t])
        grup = t.potriviri.filter(grup__gt='')
        self.assertEqual(grup.count(), 2)
        potrivire.confirma(grup.first())
        a.refresh_from_db(), b.refresh_from_db(), t.refresh_from_db()
        self.assertEqual(t.stare, 'potrivita')
        self.assertEqual((a.platita_la, b.platita_la), (dt.date(2026, 10, 12), dt.date(2026, 10, 12)))
        self.assertEqual(alocare.nealocat(t), 0)

    def test_confirma_sigure_include_combinatia(self):
        self.doc('DLEC 0147', '4000.00'), self.doc('DLEC 0152', '500.00')
        t = self.tr('-4500.00')
        potrivire.propune([t])
        self.assertEqual(potrivire.confirma_sigure(self.f), 1)
        t.refresh_from_db()
        self.assertEqual(t.stare, 'potrivita')

    def test_fara_partener_potrivit_nu_inventeaza_combinatii(self):
        self.doc('X1', '4000.00', nume='ALT FURNIZOR SRL', iban='RO11INGB0000999900000009')
        self.doc('X2', '500.00', nume='ALT FURNIZOR SRL', iban='RO11INGB0000999900000009')
        self.assertEqual(potrivire.combinatii(self.tr('-4500.00')), [])

    def test_incasare_acopera_mai_multe_facturi_emise(self):
        c = Client.objects.create(firma=self.f, denumire='PORKPROD SRL', cif='18595092', adresa='S', oras='A', judet='RO-AR')
        s = SerieFactura.objects.create(firma=self.f, serie='CAP', urmatorul_numar=100)
        facturi = []
        for suma in ('9000', '10000'):
            fa = Factura.objects.create(firma=self.f, client=c, serie=s, data_emitere=dt.date(2026, 9, 1))
            LinieFactura.objects.create(factura=fa, denumire='S', pret_unitar=Decimal(suma), cota_tva=Decimal('0'))
            fa.emite()
            fa.mediu_trimitere = 'prod'
            fa.save()
            facturi.append(fa)
        t = self.tr('19000.00', 'PLATA FACTURI', contra='PORKPROD SRL', iban='', cui='18595092')
        combos = potrivire.combinatii(t)
        self.assertEqual({p['obj'] for p in combos[0]}, set(facturi))
        potrivire.propune([t])
        potrivire.confirma(t.potriviri.first())
        for fa in facturi:
            fa.refresh_from_db()
            self.assertEqual(fa.incasata_la, dt.date(2026, 10, 12))


class AlocareManualaTests(_Baza):
    def test_plata_partiala_lasa_documentul_restant_apoi_se_completeaza(self):
        d = self.doc('FDB26 72804798', '170.14', nume='DIGI TEST SA', iban='RO11INGB0000999900000009')
        t1 = self.tr('-160.65', 'Digi', contra='Digi Test', iban='RO11INGB0000999900000009', zi=10)
        alocare.aloca(t1, [('spv', d.pk, Decimal('160.65'))])
        d.refresh_from_db(), t1.refresh_from_db()
        self.assertIsNone(d.platita_la)                          # încă nu e plătit integral
        self.assertEqual((d.platit, d.restant), (Decimal('160.65'), Decimal('9.49')))
        self.assertEqual(d.stare_plata[0], 'warn')
        self.assertIn('parțial', d.stare_plata[1])
        self.assertEqual(t1.stare, 'potrivita')                  # tranzacția e alocată integral
        t2 = self.tr('-9.49', 'Digi rest', contra='Digi Test', iban='RO11INGB0000999900000009', zi=12)
        alocare.aloca(t2, [('spv', d.pk, Decimal('9.49'))])
        d.refresh_from_db()
        self.assertEqual(d.platita_la, dt.date(2026, 10, 12))
        self.assertEqual(d.restant, 0)

    def test_tranzactia_mai_mare_decat_documentele_ramane_partiala(self):
        a, b = self.doc('A', '4000.00'), self.doc('B', '500.00')
        t = self.tr('-5000.00')
        alocare.aloca(t, [('spv', a.pk, Decimal('4000')), ('spv', b.pk, Decimal('500'))])
        t.refresh_from_db()
        self.assertEqual(t.stare, 'partiala')
        self.assertEqual(alocare.nealocat(t), Decimal('500.00'))
        # restul se alocă ulterior pe alt document
        c = self.doc('C', '800.00')
        alocare.aloca(t, [('spv', c.pk, Decimal('500'))])
        t.refresh_from_db()
        self.assertEqual(t.stare, 'potrivita')

    def test_validari(self):
        d = self.doc('A', '100.00')
        t = self.tr('-100.00')
        with self.assertRaises(ValueError):
            alocare.aloca(t, [])                                              # nimic selectat
        with self.assertRaises(ValueError):
            alocare.aloca(t, [('spv', d.pk, Decimal('150'))])                 # peste restantul documentului
        with self.assertRaises(ValueError):
            alocare.aloca(t, [('spv', d.pk, Decimal('0'))])                   # sumă nulă
        e = self.doc('B', '500.00')
        with self.assertRaises(ValueError):
            alocare.aloca(t, [('spv', d.pk, Decimal('100')), ('spv', e.pk, Decimal('50'))])   # peste suma tranzacției
        with self.assertRaises(ValueError):
            alocare.aloca(t, [('spv', d.pk, Decimal('50')), ('spv', d.pk, Decimal('50'))])    # același document de două ori
        self.assertEqual(Potrivire.objects.filter(confirmata=True).count(), 0)            # nimic salvat la eroare

    def test_desfacere_totala_si_pe_alocare(self):
        a, b = self.doc('A', '4000.00'), self.doc('B', '500.00')
        t = self.tr('-4500.00')
        alocare.aloca(t, [('spv', a.pk, Decimal('4000')), ('spv', b.pk, Decimal('500'))])
        alocare.desface_alocare(t.potriviri.get(document_spv=b))
        a.refresh_from_db(), b.refresh_from_db(), t.refresh_from_db()
        self.assertEqual((a.platita_la, b.platita_la, t.stare), (dt.date(2026, 10, 12), None, 'partiala'))
        alocare.desface(t)
        a.refresh_from_db(), t.refresh_from_db()
        self.assertEqual((a.platita_la, t.stare), (None, 'nepotrivita'))

    def test_doua_tranzactii_pe_acelasi_document_nu_depasesc_restantul(self):
        d = self.doc('A', '100.00')
        t1, t2 = self.tr('-70.00', zi=10), self.tr('-70.00', zi=11)
        alocare.aloca(t1, [('spv', d.pk, Decimal('70'))])
        with self.assertRaises(ValueError):
            alocare.aloca(t2, [('spv', d.pk, Decimal('70'))])                 # mai are de plătit doar 30
        alocare.aloca(t2, [('spv', d.pk, Decimal('30'))])
        d.refresh_from_db()
        self.assertEqual(d.platita_la, dt.date(2026, 10, 11))

    def test_pool_exclude_documentele_platite_integral(self):
        a, b = self.doc('A', '100.00'), self.doc('B', '100.00')
        alocare.aloca(self.tr('-100.00'), [('spv', a.pk, Decimal('100'))])
        ids = {p['obj'] for p in alocare.pool(self.tr('-50.00'))}
        self.assertEqual(ids, {b})

    def test_dosar_numara_doar_restul_nealocat(self):
        d = self.doc('A', '100.00')
        t = self.tr('-300.00', zi=5)
        alocare.aloca(t, [('spv', d.pk, Decimal('100'))])
        lipsa = next(l for l in lipsuri.analizeaza(self.f, dt.date(2026, 10, 1))['lipsuri'] if l['cheie'] == 'banca_fara_document')
        self.assertIn('200.00', lipsa['detaliu'])


class AlocareVederiTests(_Baza):
    def setUp(self):
        super().setUp()
        self.u = get_user_model().objects.create_user('al', password='p')
        AccesFirma.objects.create(user=self.u, firma=self.f)
        self.client.login(username='al', password='p')

    def test_pagina_arata_combinatia_si_tabelul_de_selectie(self):
        from apps.firme.test_helpers import inertia_page

        a, b = self.doc('DLEC 0147', '4000.00'), self.doc('DLEC 0152', '500.00')
        t = self.tr('-4500.00')
        r = self.client.get(f'/banca/tranzactii/{t.pk}/')
        props = inertia_page(r)['props']
        self.assertEqual(len(props['combos']), 1)
        self.assertEqual(len(props['combos'][0]), 2)
        self.assertTrue(any(p['id'] == f'spv:{a.pk}' for p in props['pool']))

    def test_selectie_multipla_cu_sume_si_virgula(self):
        from apps.firme.test_helpers import inertia_page

        a, b = self.doc('A', '4000.00'), self.doc('B', '500.00')
        t = self.tr('-4300.00')
        r = self.client.post(f'/banca/tranzactii/{t.pk}/aloca/', {
            'doc': [f'spv:{a.pk}', f'spv:{b.pk}'], f'suma_spv_{a.pk}': '4000,00', f'suma_spv_{b.pk}': '300.00'})
        self.assertEqual(r.status_code, 302)
        a.refresh_from_db(), b.refresh_from_db(), t.refresh_from_db()
        self.assertEqual((t.stare, a.platita_la), ('potrivita', dt.date(2026, 10, 12)))
        self.assertIsNone(b.platita_la)                                       # doar 300 din 500
        self.assertEqual(b.restant, Decimal('200.00'))
        pag = self.client.get(f'/banca/tranzactii/{t.pk}/')
        self.assertEqual(len(inertia_page(pag)['props']['alocari']), 2)

    def test_alocare_peste_suma_este_refuzata_cu_mesaj(self):
        from apps.firme.test_helpers import flash_text

        a = self.doc('A', '4000.00')
        t = self.tr('-100.00')
        r = self.client.post(f'/banca/tranzactii/{t.pk}/aloca/', {'doc': [f'spv:{a.pk}'], f'suma_spv_{a.pk}': '500'}, follow=True)
        self.assertIn('nealocați', flash_text(r))
        self.assertEqual(Potrivire.objects.filter(confirmata=True).count(), 0)

    def test_desfacere_din_pagina_si_izolare(self):
        a = self.doc('A', '100.00')
        t = self.tr('-100.00')
        alocare.aloca(t, [('spv', a.pk, Decimal('100'))])
        p = t.potriviri.get()
        alta = firma('70707070')
        cont2 = ContBancar.objects.create(firma=alta, iban='RO11INGB0000999900000077')
        strain = TranzactieBancara.objects.create(firma=alta, cont=cont2, data=dt.date(2026, 10, 1), suma=Decimal('-5'), cheie_dedup='z')
        self.assertEqual(self.client.post(f'/banca/tranzactii/{strain.pk}/aloca/', {}).status_code, 404)
        self.assertEqual(self.client.post(f'/banca/alocari/{p.pk}/desface/').status_code, 302)
        a.refresh_from_db()
        self.assertIsNone(a.platita_la)

    def test_lista_arata_combinatii_si_partiale(self):
        from apps.firme.test_helpers import inertia_page

        a, b = self.doc('A', '4000.00'), self.doc('B', '500.00')
        t = self.tr('-4500.00')
        potrivire.propune([t])
        items = inertia_page(self.client.get('/banca/tranzactii/'))['props']['items']
        self.assertEqual(len(items[0]['etichete']), 2)
        potrivire.confirma(t.potriviri.first())
        t2 = self.tr('-700.00', zi=13)
        c = self.doc('C', '200.00')
        alocare.aloca(t2, [('spv', c.pk, Decimal('200'))])
        pagina = self.client.get('/banca/tranzactii/?stare=partiala')
        item = inertia_page(pagina)['props']['items'][0]
        self.assertEqual(item['stare_display'], 'Parțial alocată')
        self.assertEqual(item['nealocat'], '500.00')
