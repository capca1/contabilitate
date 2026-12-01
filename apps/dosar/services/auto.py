"""Trimiterea AUTOMATĂ a dosarului lunar: când luna s-a încheiat și dosarul e complet, se grupează
și se trimite contabilului pe e-mail — o singură dată pe lună și firmă (o trimitere manuală reușită către contabil o numără).

Un dosar este „complet" când nu mai are lipsuri deschise (extras încărcat, documente recurente
acoperite, facturi emise validate la ANAF, facturi primite descărcate; lipsurile justificate
nu mai contează) și conține cel puțin un document. Dacă ceva lipsește, nu se trimite nimic; luna
rămâne în așteptare și se reevaluează la fiecare rulare (zilnic).
"""
from __future__ import annotations

import datetime as dt
import logging

from apps.firme.models import Firma

from ..models import TrimitereDosar
from . import export, lipsuri

logger = logging.getLogger(__name__)


def _deja_trimis(firma, luna) -> bool:
    """Luna a fost deja trimisă contabilului (manual sau automat). Contează doar trimiterile reușite către adresa
    contabilului firmei; o probă trimisă altcuiva nu oprește trimiterea automată."""
    return TrimitereDosar.objects.filter(firma=firma, luna=luna, ok=True, catre__iexact=firma.email_contabil.strip()).exists()


def luni_de_evaluat(azi: dt.date, ultimele: int = 3) -> list[dt.date]:
    """Lunile încheiate: precedenta și încă `ultimele - 1` înapoi (prinde luni rămase în urmă)."""
    luna = lipsuri.luna_anterioara(azi.replace(day=1))
    out = []
    for _ in range(ultimele):
        out.append(luna)
        luna = lipsuri.luna_anterioara(luna)
    return out


def ruleaza(azi: dt.date | None = None) -> list[dict]:
    """Evaluează toate firmele cu trimitere automată. Întoarce câte o intrare pe (firmă, lună)."""
    azi = azi or dt.date.today()
    rezultate = []
    for firma in Firma.objects.filter(activa=True, dosar_trimitere_automata=True).exclude(email_contabil=''):
        for luna in luni_de_evaluat(azi):
            if _deja_trimis(firma, luna):
                continue
            a = lipsuri.analizeaza(firma, luna)
            nr_doc = len(a['emise']) + a['primite'].count() + a['incarcate'].count()
            if nr_doc == 0:
                continue                       # lună fără activitate: nimic de trimis
            if not a['complet']:
                rezultate.append({'firma': firma.denumire, 'luna': f'{luna:%Y-%m}', 'actiune': 'asteapta',
                                  'detaliu': f"{a['lipsuri_deschise']} lipsuri deschise"})
                continue
            ok, msg = export.trimite_pe_email(firma, luna, firma.email_contabil,
                                              'Trimis automat de aplicația Contabilitate: dosarul lunii este complet.',
                                              automat=True)
            logger.info('Dosar automat %s %s: %s', firma.pk, luna, msg)
            rezultate.append({'firma': firma.denumire, 'luna': f'{luna:%Y-%m}',
                              'actiune': 'trimis' if ok else 'eroare', 'detaliu': msg})
    return rezultate
