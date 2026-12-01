from .models import firme_pentru

SESSION_KEY = 'firma_activa_id'


class FirmaActivaMiddleware:
    """Atașează `request.firma` (tenantul curent) — doar dintre firmele permise."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.firma = None
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            permise = firme_pentru(user)
            fid = request.session.get(SESSION_KEY)
            firma = permise.filter(pk=fid).first() if fid else None
            if firma is None:
                firma = permise.first()
                if firma:
                    request.session[SESSION_KEY] = firma.pk
            request.firma = firma
        return self.get_response(request)
