"""Formatele reale: structura mostrelor Revolut Business și ING Business (date sintetice)."""
import datetime as dt
from decimal import Decimal

from django.test import TestCase

from apps.efactura.models import DocumentSPV
from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.firme.models import Firma

from .models import ContBancar, ImportExtras, RegulaBanca, TranzactieBancara
from .services import citire, clasificare, importer, potrivire
from .services import mapare as mp

REV_IBAN = 'RO43REVO0000111122223333'
ING_A = 'RO85INGB0000999900000001'
ING_B = 'RO77INGB0000999900000002'
DIGI_IBAN = 'RO11INGB0000999900000009'

REV_REAL = (
    'Date started (UTC),Date completed (UTC),ID,Type,State,Description,Reference,Payer,Card number,Card label,Card state,'
    'Orig currency,Orig amount,Payment currency,Amount,Total amount,Exchange rate,Fee,Fee currency,Balance,Account,'
    'International account number,Beneficiary account number,Beneficiary sort code or routing number,Beneficiary IBAN,'
    'Beneficiary BIC,Beneficiary name,MCC,Related transaction id,Spend program,Sender account,Sender name,Card references\n'
    f'2026-10-12,2026-10-12,id-1,TRANSFER,COMPLETED,To Digi Test,ID 28378195 FDB26 72804798,Titular Test,,,,RON,160.65,RON,-160.65,-160.65,,0.00,RON,25339.35,RON Main,{REV_IBAN},,,{DIGI_IBAN},INGBROBUXXX,Digi Test,,,,,,\n'
    f'2026-10-12,2026-10-12,id-2,TOPUP,COMPLETED,Money added from PORKPROD SRL,FACTURA 0622/12.10.2026,,,,,RON,30000.00,RON,30000.00,30000.00,,0.00,RON,30000.00,RON Main,{REV_IBAN},,,,,,,,,RO85BTRLRONCRT0396606101,PORKPROD SRL,\n'
    f'2026-09-25,2026-09-25,id-3,FEE,COMPLETED,Revolut Business Fee,Basic plan fee,,,,,RON,50.00,RON,-50.00,-50.00,,0.00,RON,0.00,RON Main,{REV_IBAN},,,,,,,,,,,\n'
    f'2026-09-24,2026-09-24,id-4,CARD_PAYMENT,COMPLETED,Prestige Srl,,Titular Test,516760******3334,Standard,ACTIVE,RON,434.82,RON,-434.82,-434.82,,0.00,RON,50.00,RON Main,{REV_IBAN},,,,,,5541,,,,,\n'
    f'2026-09-24,2026-09-24,id-5,TRANSFER,COMPLETED,From Titular T,,,,,,RON,484.82,RON,484.82,484.82,,0.00,RON,484.82,RON Main,{REV_IBAN},,,,,,,,,,Titular Test,\n'
)

_ING_ANTET = ("Initial balance;End balance;account number;book date;amount;currency;transaction type;counterparty's name;"
              "counterparty's address;counterparty's account;counterparty's bank;transaction details;"
              "balance after transaction;CUI Counterparty\n")

ING_REAL_A = (
    _ING_ANTET + '-126,69;;;17.02.2026;;;;;;;;;;\n'
    f';;{ING_A};17.02.2026;126,69;RON;Unauthorised negative balance set-off;;       ;{ING_B};N;;0,00;\n'
    f';;{ING_A};19.02.2026;-9800,00;RON;Garnishment payment;AJFP Test/1;       ;RO08TREZ999506702XXXXXXX;N; Nr adresa 1 Internal reference: 938286903;0,00;\n'
    f';;{ING_A};31.03.2026;-40,00;RON;Service Fee;;       ;;N; Card membership fee: 40 Card No: **** 2450;-40,00;\n'
    f';;{ING_A};31.03.2026;-0,17;RON;Interest adjustment;;       ;;N;;-40,17;\n'
    ';-62,53;;31.07.2026;;;;;;;;;;\n'
)
ING_REAL_B = (
    _ING_ANTET + '-31,94;;;17.02.2026;;;;;;;;;;\n'
    f';;{ING_B};17.02.2026;28428,00;RON;Incoming;PORKPROD SRL;       ;RO66BRDE020SV19096080200;N; PLATA FACTURI Instant reference: 1771330299344981559549 Bank reference 9314346b-ed7b-3d38-827c-0c8585c3977e;28396,06;18595092\n'
    f';;{ING_B};17.02.2026;-126,69;RON;Unauthorised negative balance set-off;;       ;{ING_A};N;;28269,37;\n'
    f';;{ING_B};26.03.2026;-10000,37;RON;Transfer ING Business;Titular Test;       ;RO78INGB0000999900000003;N; Bank reference ea0bfeb1-ebdf-3a08-9872-2feb74c9bad6;0,00;\n'
    ';-62,53;;31.07.2026;;;;;;;;;;\n'
)


def firma(cif='50505050'):
    return Firma.objects.create(denumire='Test SRL', cif=cif, platitor_tva=False, adresa='S', oras='Arad', judet='RO-AR')


class FormateRealeTests(TestCase):
    def setUp(self):
        self.f = firma()

    def _importa_auto(self, text, nume):
        tabel = citire.citeste(text.encode('utf-8'), nume)
        mapare = mp.ghiceste(tabel.antet)
        imp = ImportExtras.objects.create(firma=self.f, nume_original=nume, hash_fisier=importer.hash_continut(text.encode()))
        return tabel, mapare, importer.importa(imp, tabel, mapare, None)

    def test_mapare_ghicita_corect_pe_revolut(self):
        t = citire.citeste(REV_REAL.encode(), 'rev.csv')
        m = mp.ghiceste(t.antet)
        a = t.antet
        self.assertEqual(a[m['iban_cont']], 'International account number')
        self.assertEqual(a[m['contrapartida']], 'Beneficiary name')
        self.assertEqual(a[m['contrapartida2']], 'Sender name')
        self.assertEqual(a[m['iban_contrapartida']], 'Beneficiary IBAN')
        self.assertEqual(a[m['iban_contrapartida2']], 'Sender account')
        self.assertEqual(a[m['referinta']], 'Reference')
        self.assertEqual(a[m['id_extern']], 'ID')
        self.assertEqual(a[m['data']], 'Date completed (UTC)')

    def test_mapare_ghicita_corect_pe_ing(self):
        t = citire.citeste(ING_REAL_B.encode(), 'ing.csv')
        m = mp.ghiceste(t.antet)
        a = t.antet
        self.assertEqual(a[m['data']], 'book date')
        self.assertEqual(a[m['iban_cont']], 'account number')
        self.assertEqual(a[m['suma']], 'amount')
        self.assertEqual(a[m['contrapartida']], "counterparty's name")
        self.assertEqual(a[m['iban_contrapartida']], "counterparty's account")
        self.assertEqual(a[m['descriere']], 'transaction details')
        self.assertEqual(a[m['sold']], 'balance after transaction')
        self.assertEqual(a[m['cui_contrapartida']], 'CUI Counterparty')

    def test_revolut_cont_din_fisier_contraparte_si_referinta(self):
        _, _, r = self._importa_auto(REV_REAL, 'rev.csv')
        self.assertEqual(r['noi'], 5)
        cont = ContBancar.objects.get()
        self.assertEqual((cont.iban, cont.banca), (REV_IBAN, 'revolut'))
        t = TranzactieBancara.objects.get(id_extern='id-1')
        self.assertEqual((t.contrapartida, t.iban_contrapartida, t.referinta),
                         ('Digi Test', DIGI_IBAN, 'ID 28378195 FDB26 72804798'))
        incasare = TranzactieBancara.objects.get(id_extern='id-2')
        self.assertEqual((incasare.contrapartida, incasare.iban_contrapartida), ('PORKPROD SRL', 'RO85BTRLRONCRT0396606101'))
        self.assertEqual(incasare.data, dt.date(2026, 10, 12))

    def test_ing_doua_conturi_randuri_de_sold_sarite_cui_si_referinta(self):
        _, _, ra = self._importa_auto(ING_REAL_A, 'a.csv')
        _, _, rb = self._importa_auto(ING_REAL_B, 'b.csv')
        self.assertEqual((ra['noi'], ra['sarite']), (4, 2))        # rândurile de sold inițial/final se sar
        self.assertEqual((rb['noi'], rb['sarite']), (3, 2))
        self.assertEqual(sorted(c.iban for c in ContBancar.objects.all()), sorted([ING_A, ING_B]))
        t = TranzactieBancara.objects.get(descriere__contains='Instant reference')
        self.assertEqual((t.suma, t.cui_contrapartida, t.contrapartida), (Decimal('28428.00'), '18595092', 'PORKPROD SRL'))
        self.assertEqual(t.id_extern, '9314346b-ed7b-3d38-827c-0c8585c3977e')
        self.assertEqual(t.sold, Decimal('28396.06'))
        self.assertEqual(self._importa_auto(ING_REAL_B + '\n', 'b2.csv')[2]['noi'], 0)     # re-import: fără dubluri

    def test_clasificare_automata_proprii_comisioane_si_reguli(self):
        self._importa_auto(ING_REAL_A, 'a.csv')
        self._importa_auto(ING_REAL_B, 'b.csv')
        self._importa_auto(REV_REAL, 'r.csv')
        RegulaBanca.objects.create(firma=self.f, camp='contrapartida', contine='Titular Test', actiune='ignorata',
                                   nota='transfer către/de la asociat')
        rez = clasificare.clasifica(self.f)
        self.assertEqual(rez['proprii'], 2)
        self.assertEqual(TranzactieBancara.objects.get(descriere__startswith='Revolut Business Fee').stare, 'ignorata')
        self.assertEqual(TranzactieBancara.objects.get(tip='Service Fee').stare, 'ignorata')
        self.assertEqual(TranzactieBancara.objects.get(tip='Interest adjustment').stare, 'ignorata')
        self.assertEqual(TranzactieBancara.objects.get(tip='Transfer ING Business').stare, 'ignorata')      # regulă: asociat
        self.assertEqual(TranzactieBancara.objects.get(descriere__startswith='Prestige').stare, 'nepotrivita')   # card: cere bon
        self.assertEqual(TranzactieBancara.objects.get(descriere__contains='Nr adresa').stare, 'nepotrivita')
        # transferul între conturile proprii (ING A ↔ B) e ignorat pe ambele părți
        proprii = TranzactieBancara.objects.filter(tip='Unauthorised negative balance set-off')
        self.assertEqual({t.stare for t in proprii}, {'ignorata'})
        self.assertEqual({t.nota for t in proprii}, {'transfer între conturile proprii'})

    def test_potrivire_pe_date_reale_numar_fara_serie_si_suma_diferita(self):
        self._importa_auto(REV_REAL, 'r.csv')
        digi_a = DocumentSPV.objects.create(firma=self.f, id_anaf='d1', tip='FACTURA PRIMITA', stare='parsat', moneda='RON',
                                            numar_factura='FDB26 72804798', furnizor_nume='Digi Test SA', iban_furnizor=DIGI_IBAN,
                                            valoare_totala=Decimal('170.14'))
        digi_b = DocumentSPV.objects.create(firma=self.f, id_anaf='d2', tip='FACTURA PRIMITA', stare='parsat', moneda='RON',
                                            numar_factura='FDB26 65799004', furnizor_nume='Digi Test SA', iban_furnizor=DIGI_IBAN,
                                            valoare_totala=Decimal('160.65'))
        c = Client.objects.create(firma=self.f, denumire='PORKPROD SRL', cif='18595092', adresa='S', oras='A', judet='RO-AR')
        s = SerieFactura.objects.create(firma=self.f, serie='CAP', urmatorul_numar=622)
        fa = Factura.objects.create(firma=self.f, client=c, serie=s, data_emitere=dt.date(2026, 10, 12))
        LinieFactura.objects.create(factura=fa, denumire='S', pret_unitar=Decimal('30000'), cota_tva=Decimal('0'))
        fa.emite()
        fa.mediu_trimitere = 'prod'
        fa.save()
        cand = potrivire.candidati(TranzactieBancara.objects.get(id_extern='id-1'))
        self.assertEqual(cand[0]['obj'], digi_b)                                   # suma exactă + IBAN + nume
        a = next(x for x in cand if x['obj'] == digi_a)
        self.assertIn('sumă diferită', a['motiv'])                                  # numărul se potrivește, suma nu
        best = potrivire.candidati(TranzactieBancara.objects.get(id_extern='id-2'))[0]
        self.assertEqual(best['obj'], fa)                                           # „FACTURA 0622" fără serie
        self.assertGreaterEqual(best['scor'], 90)

    def test_incasare_potrivita_cu_factura_trimisa_din_anaf(self):
        self._importa_auto(REV_REAL, 'r.csv')
        d = DocumentSPV.objects.create(firma=self.f, id_anaf='t1', tip='FACTURA TRIMISA', stare='parsat', moneda='RON',
                                       numar_factura='CAP0622', beneficiar_nume='PORKPROD SRL', beneficiar_cif='18595092',
                                       valoare_totala=Decimal('30000.00'))
        tr = TranzactieBancara.objects.get(id_extern='id-2')
        self.assertEqual(potrivire.candidati(tr)[0]['obj'], d)
        potrivire.propune([tr])
        potrivire.confirma(tr.potriviri.get())
        d.refresh_from_db()
        self.assertEqual(d.platita_la, dt.date(2026, 10, 12))
