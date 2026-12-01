"""Conectare ANAF: autorizare OAuth cu certificat, stare token, refresh manual."""
import secrets

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from inertia import location as inertia_location
from inertia import render as inertia_render

from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import payload_dict
from apps.firme.models import firme_pentru

from .models import AnafOAuthApp, AnafTokenFirma
from .services import fctel_client, oauth_client, token_vault

SESSION_KEY = 'anaf_oauth_flow'


@firma_necesara
def conectare(request):
    legaturi = (
        AnafTokenFirma.objects.filter(firma=request.firma)
        .select_related('token__oauth_app')
    )
    return inertia_render(request, 'Efactura/Conectare', {
        'legaturi': [
            {
                'id': l.pk,
                'serial_certificat': l.token.serial_certificat or '?',
                'badge': list(l.token.badge),
                'avertizare': list(l.token.avertizare_reautorizare) if l.token.avertizare_reautorizare else None,
                'badge_acces': list(l.badge_acces),
                'refresh_expira_la': l.token.refresh_expira_la.isoformat() if l.token.refresh_expira_la else None,
            }
            for l in legaturi
        ],
        'oauth_apps': [
            {'id': a.pk, 'label': str(a)}
            for a in AnafOAuthApp.objects.filter(activ=True)
        ],
    })


@firma_necesara
@require_POST
def authorize(request):
    """Redirecționează browserul către ANAF; acolo se alege certificatul calificat."""
    oauth_app_id = payload_dict(request).get('oauth_app')
    oauth_app = get_object_or_404(AnafOAuthApp, pk=oauth_app_id, activ=True)
    state = secrets.token_urlsafe(24)
    request.session[SESSION_KEY] = {
        'state': state,
        'oauth_app': oauth_app.pk,
        'firma': request.firma.pk,
    }
    url = oauth_client.build_authorize_url(oauth_app, state=state)
    if 'X-Inertia' in request.headers:
        return inertia_location(url)
    return redirect(url)


@login_required
def callback(request):
    """Primește ?code de la ANAF, îl schimbă pe token și îl leagă de firma inițiatoare."""
    flow = request.session.get(SESSION_KEY) or {}
    if request.GET.get('error'):
        messages.error(
            request,
            f'ANAF a respins autorizarea: {request.GET["error"]} '
            f'{request.GET.get("error_description", "")}',
        )
        return redirect('efactura:conectare')
    code, state = request.GET.get('code'), request.GET.get('state')
    if not code or not flow or state != flow.get('state'):
        messages.error(request, 'Autorizare invalidă sau sesiune expirată. Reia autorizarea.')
        return redirect('efactura:conectare')

    oauth_app = get_object_or_404(AnafOAuthApp, pk=flow['oauth_app'])
    firma = get_object_or_404(firme_pentru(request.user), pk=flow['firma'])
    result = oauth_client.exchange_code(oauth_app, code)
    request.session.pop(SESSION_KEY, None)
    if not result.ok:
        messages.error(request, f'Schimbul cod→token a eșuat: {result.error}')
        return redirect('efactura:conectare')

    token = token_vault.store(oauth_app, result, firma=firma)
    leg = AnafTokenFirma.objects.get(token=token, firma=firma)
    _verifica(leg)
    messages.success(
        request,
        f'Token salvat pentru {firma.denumire} '
        f'(certificat {token.serial_certificat or "?"}) — {leg.get_stare_acces_display()}.',
    )
    return redirect('efactura:conectare')


def _verifica(leg):
    """Verificare reală a dreptului SPV: listaMesajeFactura 200 = ok, 403 = refuzat."""
    from django.utils import timezone

    token = leg.token
    if not token.access_valid():
        token_vault.refresh_if_needed(token, force=True)
        token.refresh_from_db()
    if token.access_valid():
        st = fctel_client.lista_mesaje(token, leg.firma.cif, zile=1, mediu=leg.firma.mediu_anaf).get('status')
        leg.stare_acces = {200: 'ok', 403: 'refuzat'}.get(st, 'eroare')
    else:
        leg.stare_acces = 'eroare'
    leg.verificat_la = timezone.now()
    leg.save(update_fields=['stare_acces', 'verificat_la'])


@firma_necesara
@require_POST
def verifica(request, pk):
    leg = get_object_or_404(AnafTokenFirma, pk=pk, firma=request.firma)
    _verifica(leg)
    messages.info(request, f'Acces SPV: {leg.get_stare_acces_display()}.')
    return redirect('efactura:conectare')


@firma_necesara
@require_POST
def reimprospateaza(request, pk):
    leg = get_object_or_404(AnafTokenFirma, pk=pk, firma=request.firma)
    ok = token_vault.refresh_if_needed(leg.token, force=True)
    messages.success(request, 'Token reîmprospătat.') if ok else messages.error(
        request, 'Refresh eșuat — reautorizează cu certificatul.'
    )
    return redirect('efactura:conectare')


@firma_necesara
@require_POST
def deconecteaza(request, pk):
    leg = get_object_or_404(AnafTokenFirma, pk=pk, firma=request.firma)
    leg.delete()
    messages.success(request, 'Firma a fost deconectată de la token.')
    return redirect('efactura:conectare')
