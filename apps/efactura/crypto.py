"""Criptare la repaus pentru secrete ANAF (client_secret + token-uri OAuth).

Folosim Fernet (AES-128-CBC + HMAC) din `cryptography`. Cheia vine din
`ANAF_FERNET_KEY` (`.env`, gitignored) — NICIODATĂ în repo. Generarea unei chei:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

`EncryptedTextField` criptează transparent la scriere și decriptează la citire,
deci în Python atributul ține mereu valoarea în clar, iar în DB doar tokenul
Fernet (base64). Vezi `docs/vfp/Conectare_API_ANAF_OAuth.md` §9 (Securitate).
"""
from __future__ import annotations

import logging
import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

logger = logging.getLogger(__name__)


def _get_key() -> bytes:
    key = getattr(settings, 'ANAF_FERNET_KEY', '') or os.environ.get('ANAF_FERNET_KEY', '')
    if not key:
        raise ImproperlyConfigured(
            'ANAF_FERNET_KEY lipsește din settings/.env — nu pot cripta secretele '
            'ANAF. Generează una cu '
            'python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())"'
        )
    return key.encode() if isinstance(key, str) else key


def _fernet():
    from cryptography.fernet import Fernet
    return Fernet(_get_key())


def encrypt(text: str) -> str:
    """Criptează un string în clar → token Fernet (base64 text) pentru DB."""
    if text is None or text == '':
        return ''
    return _fernet().encrypt(text.encode('utf-8')).decode('ascii')


def decrypt(token: str) -> str:
    """Decriptează un token Fernet → string în clar. Întoarce '' la token invalid
    (ex. cheie rotită) — apelantul tratează stringul gol ca „secret indisponibil".
    """
    if token is None or token == '':
        return ''
    from cryptography.fernet import InvalidToken
    try:
        return _fernet().decrypt(token.encode('ascii')).decode('utf-8')
    except (InvalidToken, ValueError):
        logger.warning('ANAF: decriptare eșuată (cheie rotită sau date corupte).')
        return ''


class EncryptedTextField(models.TextField):
    """TextField criptat la repaus. Valoarea în Python e în clar; în DB e token Fernet.

    Criptarea se face lazy (doar la scriere/citire efectivă), deci `makemigrations`
    și `migrate` nu au nevoie de cheie. Cheia e obligatorie doar când se
    scrie/citește un secret real.
    """

    def from_db_value(self, value, expression, connection):
        return decrypt(value) if value else value

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return encrypt(value) if value else value
