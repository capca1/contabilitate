"""Planificator zilnic în aplicație (un fir de fundal, un singur worker gunicorn).

Rulează o dată pe zi, după ora `DOSAR_ORA_RULARE` (implicit 07:30, ora locală):
  1. reîmprospătează token-urile ANAF și sincronizează documentele din SPV (ANAF ține doar 60 de zile),
  2. verifică facturile aflate „în prelucrare",
  3. trimite automat dosarele lunare complete.
Pornește doar când `DOSAR_SCHEDULER=1` (setat în compose-ul de producție). O rulare ratată (aplicația
oprită la 07:30) se recuperează la pornire. Dublura între procese e evitată printr-un marcaj în DB.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)
_pornit = False


def _ora_rulare():
    h, m = str(getattr(settings, 'DOSAR_ORA_RULARE', '07:30')).split(':')
    return int(h), int(m)


def ruleaza_job_zilnic() -> dict:
    """Rularea efectivă (apelabilă și din comanda de management)."""
    from apps.efactura.models import AnafToken
    from apps.efactura.services import spv_sync, token_vault
    from apps.facturare.models import Factura
    from apps.facturare.services import trimitere
    from apps.firme.models import Firma

    from .services import auto

    rez = {'tokene': 0, 'documente_noi': 0, 'facturi_verificate': 0, 'dosare': []}
    for token in AnafToken.objects.exclude(stare='revocat'):
        if token_vault.refresh_if_needed(token):
            rez['tokene'] += 1
    for firma in Firma.objects.filter(activa=True, tokene_anaf__isnull=False).distinct():
        try:
            r = spv_sync.sincronizeaza(firma)
            if r['ok']:
                rez['documente_noi'] += r['noi']
                while True:
                    d = spv_sync.descarca_urmatoarele(firma, limit=50)
                    if d['error'] or not d['ramase'] or not (d['ok'] or d['esec']):
                        break
        except Exception:
            logger.exception('Sincronizare SPV %s', firma.pk)
    for f in Factura.objects.filter(stare_anaf='in_prelucrare').select_related('firma', 'client', 'serie'):
        try:
            trimitere.verifica_stare(f)
            rez['facturi_verificate'] += 1
        except Exception:
            logger.exception('Verificare factură %s', f.pk)
    try:
        rez['dosare'] = auto.ruleaza()
    except Exception:
        logger.exception('Trimitere automată dosare')
    return rez


def _revendica_rularea() -> bool:
    """True dacă acest proces trebuie să ruleze azi (marcaj în DB, atomic)."""
    from .models import RulareJob
    azi = timezone.localdate()
    with transaction.atomic():
        job, _ = RulareJob.objects.select_for_update().get_or_create(nume='zilnic')
        if job.ultima_zi == azi:
            return False
        job.ultima_zi = azi
        job.save(update_fields=['ultima_zi'])
    return True


def _bucla():
    while True:
        try:
            h, m = _ora_rulare()
            acum = timezone.localtime()
            if (acum.hour, acum.minute) >= (h, m) and _revendica_rularea():
                logger.info('Job zilnic: pornit')
                rez = ruleaza_job_zilnic()
                logger.info('Job zilnic: gata — %s', rez)
        except Exception:
            logger.exception('Job zilnic')
        time.sleep(600)


def porneste():
    """Pornește firul o singură dată per proces."""
    global _pornit
    if _pornit:
        return
    _pornit = True
    threading.Thread(target=_bucla, name='dosar-scheduler', daemon=True).start()
    logger.info('Planificator zilnic pornit (ora %s)', getattr(settings, 'DOSAR_ORA_RULARE', '07:30'))
