"""Fir de fundal care citește documentele încărcate (OCR, partener din ANAF), unul câte unul.

Pornit în procesul gunicorn (ca planificatorul). La pornire, documentele rămase „în curs" (proces oprit la mijloc)
revin în coadă. Încărcarea unui fișier nu mai așteaptă citirea: cererea web se termină imediat.
"""
from __future__ import annotations

import logging
import threading
import time

logger = logging.getLogger(__name__)
_pornit = False


def _bucla():
    from .models import DocumentContabil
    from .services import documente as sd
    DocumentContabil.objects.filter(procesare='in_curs').update(procesare='coada')
    while True:
        try:
            if not sd.proceseaza_urmatorul():
                time.sleep(2)
        except Exception:
            logger.exception('Coada de documente')
            time.sleep(5)


def porneste():
    global _pornit
    if _pornit:
        return
    _pornit = True
    threading.Thread(target=_bucla, name='dosar-coada', daemon=True).start()
    logger.info('Coada de citire a documentelor pornită')
