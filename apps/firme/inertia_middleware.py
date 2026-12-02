from django.middleware.csrf import get_token
from inertia import share

from .models import firme_pentru


def _nav_counts(firma):
    if firma is None:
        return {}
    from apps.banca.models import Potrivire, TranzactieBancara
    from apps.contracte.services import alerte_contracte
    from apps.dosar.models import DocumentContabil
    from apps.efactura.models import DocumentSPV
    from apps.facturare.models import Factura

    de_trimis = (
        Factura.objects.filter(
            firma=firma, emisa=True, stare_anaf__in=['netrimisa', 'nok', 'eroare']
        )
        .exclude(mediu_trimitere='test')
        .count()
    )
    noi = DocumentSPV.objects.filter(firma=firma, stare='nou').count()
    fara_plata = (
        DocumentContabil.objects.filter(firma=firma, suma__isnull=False)
        .exclude(tip='extras')
        .exclude(
            pk__in=Potrivire.objects.filter(
                confirmata=True, document_contabil__isnull=False
            ).values('document_contabil')
        )
        .count()
    )
    nepotrivite = TranzactieBancara.objects.filter(
        firma=firma, stare__in=['nepotrivita', 'partiala'], suma__lt=0
    ).count()
    return {
        'de_trimis': de_trimis,
        'noi': noi,
        'fara_plata': fara_plata,
        'nepotrivite': nepotrivite,
        'contracte': alerte_contracte(firma)['total'],
    }


def _serialize_firma(firma):
    if firma is None:
        return None
    return {
        'id': firma.pk,
        'denumire': firma.denumire,
        'cif': firma.cif,
        'cif_tva': firma.cif_tva,
        'mediu_anaf': firma.mediu_anaf,
        'platitor_tva': firma.platitor_tva,
        'email_contabil': firma.email_contabil,
        'dosar_trimitere_automata': firma.dosar_trimitere_automata,
    }


class InertiaSharedMiddleware:
    """Atașează props-urile globale Inertia (utilizator, firmă activă, contoare meniu)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            firma = getattr(request, 'firma', None)
            share(
                request,
                auth={
                    'user': {
                        'id': user.pk,
                        'username': user.username,
                        'fullName': user.get_full_name() or user.username,
                        'firstName': user.first_name or user.username,
                        'isSuperuser': user.is_superuser,
                        'isStaff': user.is_staff,
                    }
                },
                firma=_serialize_firma(firma),
                firmePermise=lambda: [
                    {'id': f.pk, 'denumire': f.denumire, 'cif_tva': f.cif_tva}
                    for f in firme_pentru(user)
                ],
                navCounts=lambda: _nav_counts(firma),
                csrfToken=lambda: get_token(request),
            )
        else:
            share(
                request,
                auth={'user': None},
                firma=None,
                firmePermise=[],
                navCounts={},
            )
        return self.get_response(request)
