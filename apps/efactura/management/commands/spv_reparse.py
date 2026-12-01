"""Reparsează documentele SPV deja descărcate (din ZIP-ul arhivat), ca să completeze datele noi
(ex. datele de plată). Nu apelează ANAF.

    python manage.py spv_reparse
"""
from django.core.management.base import BaseCommand

from apps.efactura.models import DocumentSPV
from apps.efactura.services import spv_sync, ubl_parser


class Command(BaseCommand):
    help = 'Completează câmpurile parsate din ZIP-urile deja descărcate.'

    def handle(self, *args, **opts):
        n = 0
        for doc in DocumentSPV.objects.exclude(zip_arhiva='').filter(stare='parsat'):
            if not doc.e_factura:
                continue
            try:
                xml = ubl_parser.extrage_xml_din_zip(doc.zip_arhiva.open('rb').read())
                camp = ubl_parser.parseaza_factura(xml)
                camp.pop('e_credit_note', None)
                for k, v in camp.items():
                    setattr(doc, k, v)
                spv_sync.aplica_plata(doc, xml)
                doc.save()
                n += 1
            except Exception as exc:
                self.stderr.write(f'{doc.pk}: {exc}')
        self.stdout.write(f'{n} documente reparsate.')
