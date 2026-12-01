"""Job periodic (cron/Task Scheduler): reîmprospătează token-urile aproape de expirare
și verifică starea facturilor aflate „în prelucrare" la ANAF.

    python manage.py anaf_sync
"""
from django.core.management.base import BaseCommand

from apps.efactura.models import AnafToken
from apps.efactura.services import token_vault
from apps.facturare.models import Factura
from apps.efactura.services import spv_sync
from apps.firme.models import Firma
from apps.facturare.services import trimitere


class Command(BaseCommand):
    help = 'Refresh token-uri ANAF + verificare stare facturi în prelucrare.'

    def handle(self, *args, **opts):
        for token in AnafToken.objects.exclude(stare='revocat'):
            if token_vault.refresh_if_needed(token):
                self.stdout.write(f'Token {token.pk} reîmprospătat.')
        for firma in Firma.objects.filter(activa=True, tokene_anaf__isnull=False).distinct():
            r = spv_sync.sincronizeaza(firma)
            self.stdout.write(f'{firma.denumire}: lista ANAF -> ' + (f"{r['noi']} noi" if r['ok'] else r['error']))
            if r['ok']:
                while True:
                    d = spv_sync.descarca_urmatoarele(firma, limit=50)
                    self.stdout.write(f"  descarcate {d['ok']}, erori {d['esec']}, ramase {d['ramase']}")
                    if d['error'] or not d['ramase'] or not (d['ok'] or d['esec']):
                        break
        pending = Factura.objects.filter(stare_anaf='in_prelucrare').select_related('firma', 'client', 'serie')
        for f in pending:
            ok, msg = trimitere.verifica_stare(f)
            self.stdout.write(f'{f.numar_complet}: {msg}')
