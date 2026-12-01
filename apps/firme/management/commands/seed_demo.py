"""Date demo pentru dezvoltare locală: utilizator `demo` (parola = DEMO_PASSWORD din .env),
o firmă, o serie, un client și o factură emisă. Idempotent."""
import os
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.facturare.models import Client, Factura, LinieFactura, SerieFactura
from apps.firme.models import AccesFirma, Firma


class Command(BaseCommand):
    help = 'Creează date demo (doar pentru dezvoltare).'

    def handle(self, *args, **opts):
        parola = os.environ.get('DEMO_PASSWORD')
        if not parola:
            raise CommandError('Setează DEMO_PASSWORD în .env.')
        User = get_user_model()
        user, _ = User.objects.get_or_create(
            username='demo', defaults={'is_staff': True, 'is_superuser': True})
        user.set_password(parola)
        user.save()

        firma, _ = Firma.objects.get_or_create(cif='12345678', defaults=dict(
            denumire='Demo Consulting SRL', platitor_tva=True, reg_com='J40/123/2020',
            adresa='Str. Exemplu 10', oras='SECTOR1', judet='RO-B',
            iban='RO49AAAA1B31007593840000', banca='Banca Demo'))
        AccesFirma.objects.get_or_create(user=user, firma=firma, defaults={'rol': 'admin'})
        serie, _ = SerieFactura.objects.get_or_create(firma=firma, serie='DEM', defaults={'implicita': True})
        client, _ = Client.objects.get_or_create(firma=firma, cif='87654321', defaults=dict(
            denumire='Client Exemplu SA', adresa='Str. Memorandumului 5', oras='Cluj-Napoca', judet='RO-CJ'))
        if not Factura.objects.filter(firma=firma).exists():
            f = Factura.objects.create(firma=firma, client=client, serie=serie)
            LinieFactura.objects.create(factura=f, denumire='Servicii consultanță', um='HUR',
                                        cantitate=Decimal('10'), pret_unitar=Decimal('150'))
            f.emite()
        self.stdout.write('Date demo create (utilizator: demo).')
