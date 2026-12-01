from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils.formats import date_format
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, payload_dict, payload_querydict

from .forms import IncarcareForm, RecurentaForm, SetariForm, TrimiteForm
from .models import DocumentContabil, Justificare, PachetDosar, Recurenta, TrimitereDosar
from .services import export, lipsuri


def _luna(request, luna_str):
    return lipsuri.parse_luna(luna_str)


@firma_necesara
def dosar(request, luna=None):
    luna_d = _luna(request, luna)
    a = lipsuri.analizeaza(request.firma, luna_d)
    trimiteri = TrimitereDosar.objects.filter(firma=request.firma, luna=luna_d)[:5]
    pachete = PachetDosar.objects.filter(firma=request.firma, luna=luna_d)[:5]

    return inertia_render(request, 'Dosar/Dosar', {
        'luna_str': f'{luna_d:%Y-%m}',
        'eticheta': export.eticheta_luna(luna_d),
        'anterioara': f'{lipsuri.luna_anterioara(luna_d):%Y-%m}',
        'urmatoare': f'{lipsuri.luna_urmatoare(luna_d):%Y-%m}',
        'a': {
            'complet': a['complet'],
            'lipsuri_deschise': a['lipsuri_deschise'],
            'emise_nr': len(a['emise']),
            'primite_nr': a['primite'].count(),
            'incarcate_nr': a['incarcate'].count(),
            'lipsuri': [
                {
                    'cheie': l['cheie'],
                    'titlu': l['titlu'],
                    'detaliu': l['detaliu'],
                    'link': l.get('link', ''),
                    'justificata': l['justificata'],
                    'motiv': l['motiv'],
                    'gravitate': l['gravitate'],
                }
                for l in a['lipsuri']
            ],
            'emise': [
                {
                    'id': f.pk,
                    'numar_complet': f.numar_complet,
                    'client': f.client.denumire,
                    'total': str(f.total),
                    'moneda': f.moneda,
                    'emisa': f.emisa,
                    'stare_anaf': f.stare_anaf,
                }
                for f in a['emise']
            ],
            'primite': [
                {
                    'id': d.pk,
                    'numar': d.numar_factura or d.id_anaf,
                    'furnizor': d.furnizor_nume or d.cif_emitent,
                    'valoare_totala': str(d.valoare_totala) if d.valoare_totala is not None else None,
                    'moneda': d.moneda,
                }
                for d in a['primite']
            ],
            'incarcate': [
                {
                    'id': d.pk,
                    'tip_display': d.get_tip_display(),
                    'nume': str(d),
                    'descriere': d.descriere,
                    'partener': d.partener,
                    'suma': str(d.suma) if d.suma is not None else None,
                }
                for d in a['incarcate']
            ],
        },
        'tipuri': [[k, v] for k, v in DocumentContabil.TIPURI],
        'setari': {
            'email_contabil': request.firma.email_contabil,
            'dosar_trimitere_automata': request.firma.dosar_trimitere_automata,
        },
        'trimite': {
            'catre': request.firma.email_contabil,
            'mesaj': '',
        },
        'trimiteri': [
            {
                'id': t.pk,
                'trimis_la': t.trimis_la.isoformat(),
                'catre': t.catre,
                'nr_fisiere': t.nr_fisiere,
                'automat': t.automat,
                'ok': t.ok,
                'eroare': t.eroare,
            }
            for t in trimiteri
        ],
        'pachete': [
            {
                'id': p.pk,
                'creat_la': p.creat_la.isoformat(),
                'nr_fisiere': p.nr_fisiere,
                'dimensiune': p.dimensiune,
                'sursa': p.sursa,
            }
            for p in pachete
        ],
    })


@firma_necesara
@require_POST
def incarca(request, luna):
    luna_d = _luna(request, luna)
    form = IncarcareForm(request.POST, request.FILES)
    fisiere = request.FILES.getlist('fisiere')
    if not form.is_valid() or not fisiere:
        messages.error(request, 'Alege cel puțin un fișier și tipul documentului.')
        return redirect('dosar:dosar', luna=f'{luna_d:%Y-%m}')
    for f in fisiere:
        DocumentContabil.objects.create(
            firma=request.firma,
            luna=luna_d,
            tip=form.cleaned_data['tip'],
            fisier=f,
            nume_original=f.name[:255],
            partener=form.cleaned_data['partener'],
            descriere=form.cleaned_data['descriere'],
            suma=form.cleaned_data['suma'],
            data_document=form.cleaned_data['data_document'],
            incarcat_de=request.user,
        )
    messages.success(request, f'{len(fisiere)} document(e) adăugate în dosarul {export.eticheta_luna(luna_d)}.')
    return redirect('dosar:dosar', luna=f'{luna_d:%Y-%m}')


@firma_necesara
@require_POST
def sterge_document(request, pk):
    doc = get_object_or_404(DocumentContabil, pk=pk, firma=request.firma)
    luna = f'{doc.luna:%Y-%m}'
    doc.fisier.delete(save=False)
    doc.delete()
    messages.success(request, 'Document șters.')
    return redirect('dosar:dosar', luna=luna)


@firma_necesara
def descarca_document(request, pk):
    doc = get_object_or_404(DocumentContabil, pk=pk, firma=request.firma)
    from django.http import FileResponse

    return FileResponse(doc.fisier.open('rb'), as_attachment=True, filename=doc.nume_original or None)


@firma_necesara
@require_POST
def justifica(request, luna):
    luna_d = _luna(request, luna)
    body = payload_dict(request)
    cheie, motiv = str(body.get('cheie', '')), str(body.get('motiv', '')).strip()
    if not cheie or not motiv:
        messages.error(request, 'Scrie motivul justificării.')
    else:
        Justificare.objects.update_or_create(
            firma=request.firma, luna=luna_d, cheie=cheie, defaults={'motiv': motiv[:255]}
        )
        messages.success(request, 'Lipsa a fost marcată ca justificată.')
    return redirect('dosar:dosar', luna=f'{luna_d:%Y-%m}')


@firma_necesara
@require_POST
def anuleaza_justificare(request, luna):
    luna_d = _luna(request, luna)
    cheie = str(payload_dict(request).get('cheie', ''))
    Justificare.objects.filter(firma=request.firma, luna=luna_d, cheie=cheie).delete()
    return redirect('dosar:dosar', luna=f'{luna_d:%Y-%m}')


@firma_necesara
def zip_luna(request, luna):
    luna_d = _luna(request, luna)
    c = export.colecteaza(request.firma, luna_d)
    continut = export._zip(c.entries, c)
    export.arhiveaza(request.firma, luna_d, c, 'descarcare', request.user, continut)
    resp = HttpResponse(continut, content_type='application/zip')
    resp['Content-Disposition'] = f'attachment; filename="{export._nume_zip(request.firma, luna_d)}"'
    return resp


@firma_necesara
def arhiva(request):
    """Pachetele lunare păstrate pe server, grupate pe lună."""
    pachete = PachetDosar.objects.filter(firma=request.firma).order_by('-luna', '-creat_la')
    grupuri = []
    cur_luna = None
    for p in pachete:
        if cur_luna != p.luna:
            cur_luna = p.luna
            grupuri.append({'luna_label': date_format(p.luna, 'F Y'), 'pachete': []})
        grupuri[-1]['pachete'].append({
            'id': p.pk,
            'creat_la': p.creat_la.isoformat(),
            'nume': p.nume,
            'nr_fisiere': p.nr_fisiere,
            'dimensiune': p.dimensiune,
            'sursa': p.sursa,
            'nr_lipsuri': p.nr_lipsuri,
        })
    return inertia_render(request, 'Dosar/Arhiva', {'grupuri': grupuri})


@firma_necesara
def descarca_pachet(request, pk):
    from django.http import FileResponse

    p = get_object_or_404(PachetDosar, pk=pk, firma=request.firma)
    return FileResponse(p.fisier.open('rb'), as_attachment=True, filename=p.nume)


@firma_necesara
@require_POST
def trimite(request, luna):
    luna_d = _luna(request, luna)
    form = TrimiteForm(payload_querydict(request))
    if not form.is_valid():
        messages.error(request, 'Adresa de e-mail a contabilului nu este validă.')
    else:
        ok, msg = export.trimite_pe_email(
            request.firma, luna_d, form.cleaned_data['catre'], form.cleaned_data['mesaj'], request.user
        )
        (messages.success if ok else messages.error)(request, msg)
        if ok and not request.firma.email_contabil:
            request.firma.email_contabil = form.cleaned_data['catre']
            request.firma.save(update_fields=['email_contabil'])
    return redirect('dosar:dosar', luna=f'{luna_d:%Y-%m}')


@firma_necesara
@require_POST
def setari(request, luna):
    """E-mailul contabilului + trimiterea automată (pe firma activă)."""
    form = SetariForm(payload_querydict(request))
    if form.is_valid():
        f = request.firma
        f.email_contabil = form.cleaned_data['email_contabil']
        f.dosar_trimitere_automata = form.cleaned_data['dosar_trimitere_automata'] and bool(f.email_contabil)
        f.save(update_fields=['email_contabil', 'dosar_trimitere_automata'])
        messages.success(
            request,
            'Setările dosarului au fost salvate.'
            + (' Trimiterea automată este ACTIVĂ.' if f.dosar_trimitere_automata else ''),
        )
    else:
        messages.error(request, 'E-mail invalid.')
    return redirect('dosar:dosar', luna=luna)


@firma_necesara
def recurente(request):
    form = RecurentaForm(payload_querydict(request) if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        r = form.save(commit=False)
        r.firma = request.firma
        r.save()
        messages.success(request, 'Document recurent adăugat.')
        return redirect('dosar:recurente')

    body = payload_dict(request) if request.method == 'POST' else {}
    return inertia_render(request, 'Dosar/Recurente', {
        'recurente': [
            {'id': r.pk, 'partener': r.partener, 'cif': r.cif, 'descriere': r.descriere}
            for r in Recurenta.objects.filter(firma=request.firma)
        ],
        'initial': {
            'partener': str(body.get('partener', '')),
            'cif': str(body.get('cif', '')),
            'descriere': str(body.get('descriere', '')),
        },
        'errors': form_errors(form) if request.method == 'POST' else {},
    })


@firma_necesara
@require_POST
def sterge_recurenta(request, pk):
    get_object_or_404(Recurenta, pk=pk, firma=request.firma).delete()
    return redirect('dosar:recurente')
