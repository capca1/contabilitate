"""Decodare claim-uri JWT ANAF — FĂRĂ verificare criptografică.

Conform `docs/tickets/10_efactura_conectare_oauth.md` §4: „Decodează JWT-ul
pentru serial_certificate și exp (nu-l verifica criptografic local — doar citește
claim-urile pentru seif)". Nu adăugăm dependența PyJWT: un JWT e trei segmente
base64url separate prin `.`; ne interesează doar payload-ul (segmentul din mijloc).
"""
from __future__ import annotations

import base64
import json
import logging
from datetime import datetime
from datetime import timezone as dt_timezone

logger = logging.getLogger(__name__)


def decode_claims(token: str) -> dict:
    """Întoarce dict-ul de claim-uri din payload-ul JWT. `{}` la orice eroare."""
    if not token:
        return {}
    try:
        payload_b64 = token.split('.')[1]
        # base64url fără padding → adăugăm padding-ul lipsă
        padding = '=' * (-len(payload_b64) % 4)
        raw = base64.urlsafe_b64decode(payload_b64 + padding)
        return json.loads(raw)
    except (IndexError, ValueError, json.JSONDecodeError) as exc:
        logger.warning('ANAF: nu pot decoda claim-urile JWT (%s).', exc)
        return {}


def serial_certificat(token: str) -> str:
    """Extrage serialul certificatului din claim-uri (mai multe denumiri posibile)."""
    c = decode_claims(token)
    for key in ('serial_certificate', 'serial_certificat', 'serialNumber', 'serial'):
        val = c.get(key)
        if val:
            return str(val)
    return ''


def expira_la(token: str) -> datetime | None:
    """Întoarce `exp` (claim JWT) ca datetime aware (UTC), sau None dacă lipsește."""
    exp = decode_claims(token).get('exp')
    if not exp:
        return None
    try:
        return datetime.fromtimestamp(int(exp), tz=dt_timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None
