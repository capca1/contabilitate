"""Documente externe: încărcare, completare, potrivire cu plățile din extrase."""
import mimetypes
from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.banca.models import Potrivire, TranzactieBancara
from apps.banca.services import alocare, potrivire
from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, page_meta, payload_dict, payload_querydict

from .forms import DocumentForm
from .models import DocumentContabil
from .services import documente as sd


def _doc(request, pk):
    return get_object_or_404(DocumentContabil, pk=pk, firma=request.firma)


def _cu_stare(qs):
    """Atașează `platit` / `restant` / `nr_alocari` fiecărui document (pentru listă)."""
    out = []
    for d in qs:
        d.platit = alocare.platit_document(d)
        d.restant = max(abs(d.suma or Decimal('0')) - d.platit, Decimal('0')) if d.suma is not None else None
        out.append(d)
    return out


@firma_necesara
def documente(request):
    qs = DocumentContabil.objects.filter(firma=request.firma).exclude(tip='extras')
    f = {k: request.GET.get(k, '').strip() for k in ('stare', 'q', 'directie')}
    if f['q']:
        qs = qs.filter(
            Q(partener__icontains=f['q'])
            | Q(numar__icontains=f['q'])
            | Q(nume_original__icontains=f['q'])
            | Q(cui_partener__icontains=f['q'])
        )
    if f['directie'] in ('primit', 'emis'):
        qs = qs.filter(directie=f['directie'])
    platite_ids = set(
        Potrivire.objects.filter(confirmata=True, document_contabil__isnull=False)
        .values_list('document_contabil', flat=True)
    )
    toate = list(qs.order_by('-data_document', '-creat_la'))
    for d in toate:
        d.are_plata = d.pk in platite_ids
    stat = {
        'total': len(toate),
        'incomplete': sum(1 for d in toate if d.incomplet),
        'fara_plata': sum(1 for d in toate if not d.incomplet and not d.are_plata),
    }
    if f['stare'] == 'incomplete':
        toate = [d for d in toate if d.incomplet]
    elif f['stare'] == 'fara_plata':
        toate = [d for d in toate if not d.incomplet and not d.are_plata]
    elif f['stare'] == 'cu_plata':
        toate = [d for d in toate if d.are_plata]
    pagina = Paginator(_cu_stare(toate[:2000]), 40).get_page(request.GET.get('p'))
    in_lucru = DocumentContabil.objects.filter(firma=request.firma, procesare__in=['coada', 'in_curs']).count()
    return inertia_render(request, 'Dosar/Documente', {
        'items': [
            {
                'id': d.pk,
                'procesare': d.procesare,
                'data_document': d.data_document.isoformat() if d.data_document else None,
                'tip_display': d.get_tip_display(),
                'numar': d.numar,
                'nume_original': d.nume_original,
                'directie': d.directie,
                'citit_ocr': d.citit_ocr,
                'partener': d.partener,
                'cui_partener': d.cui_partener,
                'suma': str(d.suma) if d.suma is not None else None,
                'moneda': d.moneda,
                'platit': str(d.platit),
                'restant': str(d.restant) if d.restant is not None else None,
            }
            for d in pagina
        ],
        'pagination': page_meta(pagina),
        'f': f,
        'stat': stat,
        'in_lucru': in_lucru,
    })


@firma_necesara
@require_POST
def incarca(request):
    directie = request.POST.get('directie') if request.POST.get('directie') in ('primit', 'emis') else 'primit'
    fisiere = request.FILES.getlist('fisiere')
    if not fisiere:
        messages.error(request, 'Alege cel puțin un fișier.')
        return redirect('dosar:documente')
    create, erori = [], []
    for f in fisiere:
        try:
            create.append(sd.creeaza(request.firma, f.name, f.read(), request.user, directie, amana=True))
        except sd.EroareDocument as exc:
            erori.append(str(exc))
    if create:
        messages.success(
            request,
            f'{len(create)} document(e) încărcate. Se citesc în fundal (OCR, partener din ANAF): '
            'datele apar în câteva secunde, pagina se actualizează singură.',
        )
    for e in erori[:5]:
        messages.error(request, e)
    if len(create) == 1:
        return redirect('dosar:document', pk=create[0].pk)
    return redirect('dosar:documente')


@firma_necesara
def document(request, pk):
    d = _doc(request, pk)
    form = DocumentForm(payload_querydict(request) if request.method == 'POST' else None, instance=d)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        sd.actualizeaza_luna(obj)
        obj.save()
        messages.success(request, 'Document salvat.')
        return redirect('dosar:document', pk=pk)

    alocari = list(Potrivire.objects.filter(document_contabil=d, confirmata=True).select_related('tranzactie', 'tranzactie__cont'))
    posibile = potrivire.tranzactii_pentru_document(d)
    platit = alocare.platit_document(d)
    restant = alocare.restant_document(d) if d.suma is not None else None
    body = payload_dict(request) if request.method == 'POST' else {}

    initial = {
        'tip': str(body.get('tip', d.tip)) if request.method == 'POST' else d.tip,
        'directie': str(body.get('directie', d.directie)) if request.method == 'POST' else d.directie,
        'numar': str(body.get('numar', d.numar)) if request.method == 'POST' else d.numar,
        'partener': str(body.get('partener', d.partener)) if request.method == 'POST' else d.partener,
        'cui_partener': str(body.get('cui_partener', d.cui_partener)) if request.method == 'POST' else d.cui_partener,
        'data_document': (
            str(body.get('data_document', ''))
            if request.method == 'POST'
            else (d.data_document.isoformat() if d.data_document else '')
        ),
        'suma': (
            str(body.get('suma', ''))
            if request.method == 'POST'
            else (str(d.suma) if d.suma is not None else '')
        ),
        'moneda': str(body.get('moneda', d.moneda)) if request.method == 'POST' else d.moneda,
        'descriere': str(body.get('descriere', d.descriere)) if request.method == 'POST' else d.descriere,
    }

    return inertia_render(request, 'Dosar/Document', {
        'd': {
            'id': d.pk,
            'tip_display': d.get_tip_display(),
            'numar': d.numar,
            'partener': d.partener,
            'data_document': d.data_document.isoformat() if d.data_document else None,
            'nume_original': d.nume_original,
            'suma': str(d.suma) if d.suma is not None else None,
            'procesare': d.procesare,
            'eroare_procesare': d.eroare_procesare,
            'citit_ocr': d.citit_ocr,
            'text_ocr': d.text_ocr,
            'incomplet': d.incomplet,
        },
        'initial': initial,
        'errors': form_errors(form) if request.method == 'POST' else {},
        'choices': {
            'tipuri': [[k, v] for k, v in DocumentContabil.TIPURI],
            'directii': [['primit', 'Primit (cheltuială)'], ['emis', 'Emis (încasare)']],
        },
        'alocari': [
            {
                'id': p.pk,
                'tranzactie_id': p.tranzactie.pk,
                'data': p.tranzactie.data.isoformat(),
                'banca': p.tranzactie.cont.get_banca_display(),
                'contrapartida': p.tranzactie.contrapartida,
                'descriere': p.tranzactie.descriere,
                'suma': str(p.suma),
            }
            for p in alocari
        ],
        'posibile': [
            {
                'tranzactie_id': x['t'].pk,
                'data': x['t'].data.isoformat(),
                'suma': str(x['t'].suma),
                'moneda': x['t'].moneda,
                'contrapartida': x['t'].contrapartida,
                'descriere': x['t'].descriere,
                'banca': x['t'].cont.get_banca_display(),
                'scor': x['scor'],
                'motiv': x['motiv'],
            }
            for x in posibile
        ],
        'platit': str(platit),
        'restant': str(restant) if restant is not None else None,
        'imagine': (d.nume_original or '').lower().endswith(('.jpg', '.jpeg', '.png', '.webp')),
        'pdf': (d.nume_original or '').lower().endswith('.pdf'),
    })


@firma_necesara
def fisier(request, pk):
    d = _doc(request, pk)
    tip = mimetypes.guess_type(d.nume_original or d.fisier.name)[0] or 'application/octet-stream'
    return FileResponse(d.fisier.open('rb'), content_type=tip, filename=d.nume_original or None)


@firma_necesara
@require_POST
def sterge(request, pk):
    d = _doc(request, pk)
    if Potrivire.objects.filter(document_contabil=d, confirmata=True).exists():
        messages.error(request, 'Documentul e alocat unor plăți: desfă întâi alocările.')
        return redirect('dosar:document', pk=pk)
    d.fisier.delete(save=False)
    d.delete()
    messages.success(request, 'Document șters.')
    return redirect('dosar:documente')


@firma_necesara
@require_POST
def aloca(request, pk):
    """Alocă documentul unei tranzacții (suma = cât poate acoperi: min(restant, nealocat))."""
    d = _doc(request, pk)
    tranzactie_id = payload_dict(request).get('tranzactie')
    t = get_object_or_404(TranzactieBancara, pk=tranzactie_id, firma=request.firma)
    if d.suma is None:
        messages.error(request, 'Completează întâi suma documentului.')
        return redirect('dosar:document', pk=pk)
    suma = min(alocare.restant_document(d), alocare.nealocat(t))
    try:
        alocare.aloca(t, [('contabil', d.pk, suma)], motiv='document extern')
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'Document asociat plății din {t.data:%d.%m.%Y} ({suma:.2f}).')
    return redirect('dosar:document', pk=pk)


@firma_necesara
@require_POST
def desface(request, pk):
    p = get_object_or_404(Potrivire, pk=pk, document_contabil__firma=request.firma, confirmata=True)
    d = p.document_contabil
    alocare.desface_alocare(p)
    messages.success(request, 'Alocarea a fost desfăcută.')
    return redirect('dosar:document', pk=d.pk)


@firma_necesara
@require_POST
def ocr_document(request, pk):
    """(Re)citește un document cu OCR; completează doar câmpurile goale."""
    from .services import ocr as modul_ocr

    d = _doc(request, pk)
    if not modul_ocr.disponibil():
        messages.error(request, 'OCR-ul nu este disponibil pe acest server.')
    elif sd.citeste_ocr(d):
        messages.success(request, 'Document citit prin OCR; verifică datele completate.')
    else:
        messages.warning(request, 'Nu am găsit text în document (imagine neclară sau fără text tipărit).')
    return redirect('dosar:document', pk=pk)


@firma_necesara
@require_POST
def ocr_incomplete(request):
    """Pune în coadă pentru citire (OCR) documentele incomplete; rularea se face în fundal."""
    from .services import ocr as modul_ocr

    if not modul_ocr.disponibil():
        messages.error(request, 'OCR-ul nu este disponibil pe acest server.')
        return redirect('dosar:documente')
    candidati = [d for d in DocumentContabil.objects.filter(firma=request.firma, citit_ocr=False).exclude(tip='extras')
                 if d.incomplet]
    n = sd.pune_in_coada(candidati)
    messages.success(request, f'{n} documente puse la citit în fundal; pagina se actualizează singură.')
    return redirect(reverse('dosar:documente') + '?stare=incomplete')
