"""Client OAuth 2.0 ANAF — Authorization Code + refresh (identic cu pkptooldjango).

Particularități ANAF: `token_content_type=jwt` (query la authorize, body la token),
autentificare client prin Basic Auth, access JWT 90 zile, refresh JWT 365 zile,
codul e valabil ~60 s. Autorizarea cere certificatul calificat în browser.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.utils import timezone

from . import jwt_utils

AUTHORIZE_URL = 'https://logincert.anaf.ro/anaf-oauth2/v1/authorize'
TOKEN_URL = 'https://logincert.anaf.ro/anaf-oauth2/v1/token'
ACCESS_TTL_ZILE = 90
REFRESH_TTL_ZILE = 365


@dataclass
class TokenResult:
    ok: bool = False
    error: str = ''
    http_status: int | None = None
    access_token: str = ''
    refresh_token: str = ''
    serial_certificat: str = ''
    access_expira_la: object = None
    refresh_expira_la: object = None
    raw: dict = field(default_factory=dict)


def build_authorize_url(oauth_app, state: str = '') -> str:
    params = {
        'response_type': 'code',
        'client_id': oauth_app.client_id,
        'redirect_uri': oauth_app.redirect_uri,
        'token_content_type': 'jwt',
    }
    if state:
        params['state'] = state
    return f'{AUTHORIZE_URL}?{urlencode(params)}'


def _basic_auth_header(oauth_app) -> str:
    raw = f'{oauth_app.client_id}:{oauth_app.client_secret}'.encode()
    return 'Basic ' + base64.b64encode(raw).decode('ascii')


def _post_token(oauth_app, body: dict) -> TokenResult:
    headers = {
        'Authorization': _basic_auth_header(oauth_app),
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'application/json',
    }
    try:
        resp = requests.post(TOKEN_URL, data=body, headers=headers,
                             timeout=settings.EXTERNAL_TIMEOUT)
    except requests.RequestException as exc:
        return TokenResult(error=f'ANAF indisponibil: {exc}')

    result = TokenResult(http_status=resp.status_code)
    try:
        data = resp.json()
    except ValueError:
        result.error = f'Răspuns ANAF non-JSON (HTTP {resp.status_code}): {resp.text[:300]}'
        return result

    result.raw = data
    if resp.status_code != 200:
        result.error = data.get('error_description') or data.get('error') \
            or f'ANAF a răspuns HTTP {resp.status_code}'
        return result

    access = data.get('access_token', '')
    refresh = data.get('refresh_token', '')
    if not access:
        result.error = 'Răspuns ANAF fără access_token.'
        return result

    now = timezone.now()
    result.ok = True
    result.access_token = access
    result.refresh_token = refresh
    result.serial_certificat = jwt_utils.serial_certificat(access)
    result.access_expira_la = jwt_utils.expira_la(access) or (now + timedelta(days=ACCESS_TTL_ZILE))
    result.refresh_expira_la = jwt_utils.expira_la(refresh) or (now + timedelta(days=REFRESH_TTL_ZILE))
    return result


def exchange_code(oauth_app, code: str) -> TokenResult:
    return _post_token(oauth_app, {
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': oauth_app.redirect_uri,
        'token_content_type': 'jwt',
    })


def refresh(token) -> TokenResult:
    return _post_token(token.oauth_app, {
        'grant_type': 'refresh_token',
        'refresh_token': token.refresh_token,
        'token_content_type': 'jwt',
    })
