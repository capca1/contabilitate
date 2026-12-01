import datetime as dt
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.banca.models import ContBancar, TranzactieBancara
from apps.dosar.services import lipsuri
from apps.firme.models import AccesFirma, Firma

from .models import MiscareSold, Persoana
from .services import solduri as sv

ALIAS = 'Dan Andrei C'


def firma(cif='80808080'):
    return Firma.objects.create(denumire='Test SRL', cif=cif, platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


class _Baza(TestCase):
    def setUp(self):
        self.f = firma()
        self.cont = ContBancar.objects.create(firma=self.f, banca='revolut', iban='RO43REVO0000111122223333')
        self.dan = Persoana.objects.create(firma=self.f, nume='Dan Andrei Ciobanu', roluri='administrator, asociat, salariat',
                                           alias=ALIAS, iban='RO53REVO0000146116630418')

    def tr(self, suma, descriere='', contra='', referinta='', zi=12, iban=''):
        return TranzactieBancara.objects.create(
            firma=self.f, cont=self.cont, data=dt.date(2026, 10, zi), suma=Decimal(suma), descriere=descriere,
            contrapartida=contra, referinta=referinta, iban_contrapartida=iban,
            cheie_dedup=f'k{TranzactieBancara.objects.count()}')


class RecunoastereTests(_Baza):
    def test_nume_alias_si_iban(self):
        self.assertEqual(sv.persoana_pentru(self.tr('-100', 'To Dan Andrei Ciobanu', contra='Dan Andrei Ciobanu')), self.dan)
        self.assertEqual(sv.persoana_pentru(self.tr('50', 'From Dan Andrei C')), self.dan)                       # alias
        self.assertEqual(sv.persoana_pentru(self.tr('50', 'Virament', iban='RO53REVO0000146116630418')), self.dan)  # IBAN personal
        self.assertIsNone(sv.persoana_pentru(self.tr('-10', 'To Digi Romania', contra='Digi Romania')))
        self.assertIsNone(sv.persoana_pentru(self.tr('-10', 'To Dan Ionescu', contra='Dan Ionescu')))

    def test_aliasul_scurt_nu_prinde_alt_nume(self):
        self.assertIsNone(sv.persoana_pentru(self.tr('-10', 'Plata Dan Andrei Constantinescu', contra='Dan Andrei Constantinescu')))

    def test_propuneri_de_categorie_pe_textele_din_extrase(self):
        c = lambda suma, ref, desc='': sv.propune_categorie(self.tr(suma, desc, referinta=ref))[0]  # noqa: E731
        self.assertEqual(c('-5000', 'Rest de plata. Avans spre decontare.'), 'avans_decontare')
        self.assertEqual(c('152.22', 'Rambursare avans'), 'avans_decontare')
        self.assertEqual(c('-57950', 'Rambursare'), 'imprumut_asociat')
        self.assertEqual(c('-426.49', 'Rest de plata'), 'cheltuieli_personal')
        self.assertEqual(c('-9000', 'Salariu septembrie'), 'salariu')
        self.assertEqual(c('-1000', 'Dividende 2025'), 'dividende')
        self.assertEqual(c('391', ''), 'imprumut_asociat')


class AlocareTests(_Baza):
    def test_semn_stare_si_solduri(self):
        intrare = self.tr('3129.60', 'From Dan Andrei C')
        iesire = self.tr('-57950.00', 'To Dan Andrei Ciobanu', referinta='Rambursare', zi=13)
        sv.aloca_tranzactie(intrare, self.dan, [('imprumut_asociat', Decimal('3129.60'))])
        sv.aloca_tranzactie(iesire, self.dan, [('imprumut_asociat', Decimal('57950.00'))])
        intrare.refresh_from_db()
        self.assertEqual((intrare.stare, intrare.miscari_sold.get().suma), ('asociat', Decimal('3129.60')))
        self.assertEqual(iesire.miscari_sold.get().suma, Decimal('-57950.00'))
        rez = sv.solduri(self.dan)
        sold = {c['cod']: c['sold'] for c in rez['categorii']}
        self.assertEqual(sold['imprumut_asociat'], Decimal('-54820.40'))     # firma a rambursat mai mult decât a primit
        self.assertEqual(rez['total'], Decimal('-54820.40'))

    def test_impartire_pe_categorii_trebuie_sa_acopere_exact_tranzactia(self):
        t = self.tr('-5000.00', 'To Dan Andrei Ciobanu', referinta='Rest de plata. Avans spre decontare.')
        with self.assertRaises(ValueError):
            sv.aloca_tranzactie(t, self.dan, [('avans_decontare', Decimal('3000'))])                # lipsesc 2000
        with self.assertRaises(ValueError):
            sv.aloca_tranzactie(t, self.dan, [('avans_decontare', Decimal('3000')), ('salariu', Decimal('2500'))])   # prea mult
        self.assertEqual(MiscareSold.objects.count(), 0)
        sv.aloca_tranzactie(t, self.dan, [('avans_decontare', Decimal('3000')), ('salariu', Decimal('2000'))])
        sold = {c['cod']: c['sold'] for c in sv.solduri(self.dan)['categorii']}
        self.assertEqual((sold['avans_decontare'], sold['salariu']), (Decimal('-3000.00'), Decimal('-2000.00')))

    def test_nu_se_aloca_de_doua_ori_si_desfacerea_reface_starea(self):
        t = self.tr('100', 'From Dan Andrei C')
        sv.aloca_tranzactie(t, self.dan, [('imprumut_asociat', Decimal('100'))])
        with self.assertRaises(ValueError):
            sv.aloca_tranzactie(t, self.dan, [('imprumut_asociat', Decimal('100'))])
        sv.desface_tranzactie(t)
        t.refresh_from_db()
        self.assertEqual((t.stare, MiscareSold.objects.count()), ('nepotrivita', 0))

    def test_categorie_necunoscuta_si_suma_negativa_refuzate(self):
        t = self.tr('100', 'x')
        for alocari in ([('inexistenta', Decimal('100'))], [('salariu', Decimal('-100'))], []):
            with self.assertRaises(ValueError):
                sv.aloca_tranzactie(t, self.dan, alocari)

    def test_alta_firma_refuzata(self):
        alta = Persoana.objects.create(firma=firma('90909090'), nume='Alt Om')
        with self.assertRaises(ValueError):
            sv.aloca_tranzactie(self.tr('10', 'x'), alta, [('alte', Decimal('10'))])

    def test_registru_cu_sold_curent_si_filtru_pe_categorie(self):
        MiscareSold.objects.create(firma=self.f, persoana=self.dan, data=dt.date(2026, 9, 30), categorie='salariu', suma=Decimal('9000'))
        MiscareSold.objects.create(firma=self.f, persoana=self.dan, data=dt.date(2026, 10, 1), categorie='salariu', suma=Decimal('-9000'))
        MiscareSold.objects.create(firma=self.f, persoana=self.dan, data=dt.date(2026, 10, 2), categorie='alte', suma=Decimal('-50'))
        self.assertEqual([r['sold'] for r in sv.registru(self.dan)], [Decimal('9000'), Decimal('0'), Decimal('-50')])
        self.assertEqual([r['sold'] for r in sv.registru(self.dan, 'salariu')], [Decimal('9000'), Decimal('0')])

    def test_tranzactia_alocata_unei_persoane_nu_mai_e_lipsa_in_dosar(self):
        t = self.tr('-5000.00', 'To Dan Andrei Ciobanu', referinta='Avans', zi=5)
        chei = lambda: [l['cheie'] for l in lipsuri.analizeaza(self.f, dt.date(2026, 10, 1))['lipsuri']]  # noqa: E731
        self.assertIn('banca_fara_document', chei())
        sv.aloca_tranzactie(t, self.dan, [('avans_decontare', Decimal('5000'))])
        self.assertNotIn('banca_fara_document', chei())

    def test_propuneri_exclud_cele_deja_alocate(self):
        a, b = self.tr('-100', 'To Dan Andrei Ciobanu', contra='Dan Andrei Ciobanu'), self.tr('50', 'From Dan Andrei C')
        self.assertEqual({x['t'] for x in sv.propuneri(self.f)}, {a, b})
        sv.aloca_tranzactie(a, self.dan, [('avans_decontare', Decimal('100'))])
        self.assertEqual({x['t'] for x in sv.propuneri(self.f)}, {b})


class VederiTests(_Baza):
    def setUp(self):
        super().setUp()
        self.u = get_user_model().objects.create_user('pe', password='p')
        AccesFirma.objects.create(user=self.u, firma=self.f)
        self.client.login(username='pe', password='p')

    def test_paginile_se_randeaza(self):
        from apps.firme.test_helpers import inertia_page

        t = self.tr('-5000', 'To Dan Andrei Ciobanu', contra='Dan Andrei Ciobanu', referinta='Rest de plata. Avans spre decontare.')
        for url in ['/persoane/', '/persoane/noua/', f'/persoane/{self.dan.pk}/', f'/persoane/{self.dan.pk}/?categorie=salariu',
                    f'/persoane/{self.dan.pk}/edit/', f'/persoane/{self.dan.pk}/export.csv', f'/banca/tranzactii/{t.pk}/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(len(inertia_page(self.client.get(f'/persoane/{self.dan.pk}/'))['props']['propuneri']), 1)
        self.assertEqual(inertia_page(self.client.get(f'/banca/tranzactii/{t.pk}/'))['props']['persoana_sug_nume'], 'Dan Andrei Ciobanu')

    def test_confirmare_propuneri_si_miscare_manuala(self):
        t1 = self.tr('-5000', 'To Dan Andrei Ciobanu', contra='Dan Andrei Ciobanu', referinta='Rest de plata. Avans spre decontare.')
        t2 = self.tr('152.22', 'From Dan Andrei C', referinta='Rambursare avans', zi=10)
        self.client.post(f'/persoane/{self.dan.pk}/propuneri/', {'t': [t1.pk, t2.pk]})
        t1.refresh_from_db(), t2.refresh_from_db()
        self.assertEqual((t1.stare, t2.stare), ('asociat', 'asociat'))
        self.assertEqual({m.categorie for m in MiscareSold.objects.all()}, {'avans_decontare'})
        self.client.post(f'/persoane/{self.dan.pk}/miscare/', {'data': '2026-10-01', 'categorie': 'salariu', 'sens': '+',
                                                               'suma': '9000', 'descriere': 'Salariu net septembrie'})
        sold = {c['cod']: c['sold'] for c in sv.solduri(self.dan)['categorii']}
        self.assertEqual((sold['salariu'], sold['avans_decontare']), (Decimal('9000.00'), Decimal('-4847.78')))

    def test_alocare_din_pagina_tranzactiei_si_desfacere(self):
        from apps.firme.test_helpers import inertia_page

        t = self.tr('-300', 'To Dan Andrei Ciobanu', contra='Dan Andrei Ciobanu')
        r = self.client.post(f'/persoane/tranzactie/{t.pk}/aloca/', {'persoana': self.dan.pk, 'categorie': 'cheltuieli_personal'})
        self.assertEqual(r.status_code, 302)
        t.refresh_from_db()
        self.assertEqual(t.stare, 'asociat')
        self.assertEqual(inertia_page(self.client.get('/banca/tranzactii/'))['props']['items'][0]['stare'], 'asociat')
        self.client.post(f'/banca/tranzactii/{t.pk}/marcheaza/', {'actiune': 'redeschide'})
        t.refresh_from_db()
        self.assertEqual((t.stare, MiscareSold.objects.count()), ('nepotrivita', 0))

    def test_miscarea_din_extras_nu_se_sterge_din_pagina_persoanei(self):
        t = self.tr('100', 'From Dan Andrei C')
        sv.aloca_tranzactie(t, self.dan, [('imprumut_asociat', Decimal('100'))])
        self.client.post(f'/persoane/miscare/{MiscareSold.objects.get().pk}/sterge/')
        self.assertEqual(MiscareSold.objects.count(), 1)

    def test_izolare_intre_firme(self):
        alta = firma('70707070')
        pers = Persoana.objects.create(firma=alta, nume='Altcineva')
        m = MiscareSold.objects.create(firma=alta, persoana=pers, data=dt.date(2026, 10, 1), categorie='alte', suma=Decimal('1'))
        for url in (f'/persoane/{pers.pk}/', f'/persoane/{pers.pk}/export.csv', f'/persoane/{pers.pk}/edit/'):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(self.client.post(f'/persoane/miscare/{m.pk}/sterge/').status_code, 404)
        t = self.tr('10', 'x')
        self.assertEqual(self.client.post(f'/persoane/tranzactie/{t.pk}/aloca/', {'persoana': pers.pk, 'categorie': 'alte'}).status_code, 404)
