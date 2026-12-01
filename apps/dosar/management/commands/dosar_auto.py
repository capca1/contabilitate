"""Rulează acum jobul zilnic (sincronizare ANAF + trimitere automată dosare).

    python manage.py dosar_auto            # tot jobul
    python manage.py dosar_auto --doar-dosare
"""
from django.core.management.base import BaseCommand

from apps.dosar.scheduler import ruleaza_job_zilnic
from apps.dosar.services import auto


class Command(BaseCommand):
    help = 'Sincronizare ANAF + trimitere automată a dosarelor lunare complete.'

    def add_arguments(self, parser):
        parser.add_argument('--doar-dosare', action='store_true', help='Doar trimiterea dosarelor, fără sincronizare ANAF.')

    def handle(self, *args, **opts):
        if opts['doar_dosare']:
            for r in auto.ruleaza():
                self.stdout.write(f"{r['firma']} {r['luna']}: {r['actiune']} — {r['detaliu']}")
            return
        rez = ruleaza_job_zilnic()
        self.stdout.write(f"Token-uri reîmprospătate: {rez['tokene']}; documente SPV noi: {rez['documente_noi']}; "
                          f"facturi verificate: {rez['facturi_verificate']}")
        for r in rez['dosare']:
            self.stdout.write(f"  dosar {r['firma']} {r['luna']}: {r['actiune']} — {r['detaliu']}")
