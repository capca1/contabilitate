"""Seiful de token-uri — stocare, selecție per firmă, refresh proactiv."""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from ..models import AnafToken, AnafTokenFirma
from . import oauth_client

logger = logging.getLogger(__name__)


@transaction.atomic
def store(oauth_app, result: oauth_client.TokenResult, firma=None) -> AnafToken:
    """Upsert pe (oauth_app, serial certificat); opțional leagă token-ul de o firmă."""
    token, _ = AnafToken.objects.select_for_update().get_or_create(
        oauth_app=oauth_app, serial_certificat=result.serial_certificat or '')
    token.access_token = result.access_token
    token.refresh_token = result.refresh_token
    token.access_expira_la = result.access_expira_la
    token.refresh_expira_la = result.refresh_expira_la
    token.stare = 'activ'
    token.ultima_reimprospatare = timezone.now()
    token.save()
    if firma is not None:
        AnafTokenFirma.objects.get_or_create(token=token, firma=firma)
    return token


def refresh_if_needed(token: AnafToken, force: bool = False) -> bool:
    """Refresh proactiv; la refresh expirat marchează `reautorizare_necesara`."""
    if not force and not token.needs_refresh():
        return False
    if not token.refresh_valid():
        if token.stare != 'reautorizare_necesara':
            token.stare = 'reautorizare_necesara'
            token.save(update_fields=['stare', 'actualizat_la'])
        logger.warning('ANAF token %s: refresh expirat → reautorizare necesară.', token.pk)
        return False
    result = oauth_client.refresh(token)
    if not result.ok:
        token.stare = 'refresh_necesar'
        token.save(update_fields=['stare', 'actualizat_la'])
        logger.error('ANAF token %s: refresh eșuat — %s', token.pk, result.error)
        return False
    store(token.oauth_app, result)
    return True


def get_valid_token(firma) -> AnafToken | None:
    """Un token valid care acoperă firma (cu refresh dacă e nevoie), altfel None."""
    legaturi = (AnafTokenFirma.objects.filter(firma=firma, token__oauth_app__activ=True)
                .exclude(token__stare='revocat').select_related('token__oauth_app'))
    for leg in legaturi:
        token = leg.token
        refresh_if_needed(token)
        token.refresh_from_db()
        if token.access_valid():
            return token
    return None
