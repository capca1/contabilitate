"""Importă fișiere de extras reale într-o tranzacție ANULATĂ și raportează ce s-ar întâmpla (nu salvează nimic).

    python scripts/verifica_extrase.py fisier1.csv fisier2.csv ...
Fișierele se grupează pe firmă după ordinea argumentelor: folosește `--firma NUME` înaintea unui grup.
"""
import os
import sys
from collections import Counter

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.db import transaction  # noqa: E402

from apps.banca.models import ContBancar, ImportExtras, TranzactieBancara  # noqa: E402
from apps.banca.services import citire, clasificare, importer  # noqa: E402
from apps.banca.services import mapare as mp  # noqa: E402
from apps.firme.models import Firma  # noqa: E402
from apps.persoane.models import Persoana  # noqa: E402
from apps.persoane.services import solduri as sv  # noqa: E402


class _Rollback(Exception):
    pass


def main(args):
    grupuri, curent, persoana, alias = {}, 'implicit', None, ''
    it = iter(args)
    for a in it:
        if a == '--firma':
            curent = next(it)
        elif a == '--persoana':
            persoana = next(it)
        elif a == '--alias':
            alias = next(it)
        else:
            grupuri.setdefault(curent, []).append(a)
    try:
        with transaction.atomic():
            for i, (nume, fisiere) in enumerate(grupuri.items()):
                firma = Firma.objects.create(denumire=nume, cif=f'9000000{i}', platitor_tva=False, adresa='-', oras='-', judet='RO-B')
                print(f'\n=== Firma „{nume}" ===')
                for cale in fisiere:
                    continut = open(cale, 'rb').read()
                    tabel = citire.citeste(continut, cale)
                    mapare = mp.ghiceste(tabel.antet)
                    lipsa = [k for k, _, ob in mp.CAMPURI if ob and k not in mapare]
                    imp = ImportExtras.objects.create(firma=firma, nume_original=os.path.basename(cale),
                                                      hash_fisier=importer.hash_continut(continut))
                    din_fisier = importer.conturi_din_fisier(tabel, mapare)
                    rez = importer.importa(imp, tabel, mapare, None)
                    print(f'\n{os.path.basename(cale)}: {len(tabel.randuri)} rânduri → {rez["noi"]} noi, {rez["duplicate"]} duplicate, '
                          f'{rez["sarite"]} sărite; câmpuri obligatorii nemapate: {lipsa or "nu"}')
                    print('  conturi:', [(iban[-6:], n) for iban, n in din_fisier],
                          '| perioadă:', imp.data_start, '→', imp.data_end)
                rez = clasificare.clasifica(firma)
                tr = TranzactieBancara.objects.filter(firma=firma)
                print(f'\nTotal {tr.count()} tranzacții în {ContBancar.objects.filter(firma=firma).count()} conturi; '
                      f'clasificate automat: {rez}')
                print('  pe stare:', dict(Counter(tr.values_list('stare', flat=True))))
                print('  pe tip (nepotrivite):', dict(Counter(tr.filter(stare="nepotrivita").values_list('tip', flat=True))))
                nep = tr.filter(stare='nepotrivita', suma__lt=0)
                print(f'  plăți fără document: {nep.count()} (sumă {sum(abs(t.suma) for t in nep):.2f})')
                print('  încasări: ', tr.filter(suma__gt=0, stare='nepotrivita').count(), 'neasociate')
                if persoana:
                    p = Persoana.objects.create(firma=firma, nume=persoana, alias=alias)
                    prop = sv.propuneri(firma)
                    from collections import defaultdict
                    pe_cat = defaultdict(lambda: [0, 0.0])
                    for x in prop:
                        pe_cat[x['categorie']][0] += 1
                        pe_cat[x['categorie']][1] += float(x['t'].suma)
                    print(f'  >> {persoana}: {len(prop)} tranzacții recunoscute')
                    for cat, (n, suma) in sorted(pe_cat.items()):
                        print(f'     {cat:22s} {n:3d} tranzacții, sold net propus {suma:12.2f}')
                    for x in prop:
                        sv.aloca_tranzactie(x['t'], p, [(x['categorie'], abs(x['t'].suma))])
                    rez_s = sv.solduri(p)
                    print('     sold net total:', rez_s['total'])
                bani = ContBancar.objects.filter(firma=firma)
                for c in bani:
                    ultima = c.tranzactii.exclude(sold__isnull=True).order_by('-data', '-ordine', '-id').first()
                    print(f'  cont {c.get_banca_display()} …{c.iban[-6:]}: {c.tranzactii.count()} tranzacții, '
                          f'ultimul sold {ultima.sold if ultima else "-"}')
            raise _Rollback
    except _Rollback:
        print('\n(tranzacție anulată — nimic salvat)')


if __name__ == '__main__':
    main(sys.argv[1:])
