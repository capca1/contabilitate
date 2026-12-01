from django.conf import settings
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from .inertia_utils import form_errors, payload_dict, payload_querydict
from .middleware import SESSION_KEY
from .models import firme_pentru


def login_view(request):
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)
    next_url = request.GET.get('next') or payload_dict(request).get('next') or ''
    errors = {}
    if request.method == 'POST':
        form = AuthenticationForm(request, data=payload_querydict(request))
        if form.is_valid():
            auth_login(request, form.get_user())
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect(settings.LOGIN_REDIRECT_URL)
        errors = form_errors(form)
    return inertia_render(request, 'Auth/Login', {'next': next_url, 'errors': errors})


@login_required
def alege(request):
    return inertia_render(request, 'Firme/Alege')


@login_required
@require_POST
def comuta(request, pk):
    firma = get_object_or_404(firme_pentru(request.user), pk=pk)
    request.session[SESSION_KEY] = firma.pk
    next_url = payload_dict(request).get('next') or 'dashboard'
    return redirect(next_url)
