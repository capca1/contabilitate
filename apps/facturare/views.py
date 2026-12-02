from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404, HttpResponse, JsonResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, payload_dict, payload_querydict
from apps.firme.models import JUDETE

from .forms import ClientForm, FacturaForm, LinieFormSet
from .models import Client, Factura, LinieFactura, SerieFactura
from .services import pdf, trimitere, ubl, verificare


@firma_necesara
def dashboard(request):
    import datetime as dt

    from apps.contracte.services import alerte_contracte
    from apps.efactura.models import AnafTokenFirma, DocumentSPV

    firma = request.firma
    azi = dt.date.today()
    reale = Factura.objects.filter(firma=firma, emisa=True).exclude(mediu_trimitere='test')
    de_trimis = list(reale.filter(stare_anaf__in=['netrimisa', 'nok', 'eroare']).select_related('client', 'serie'))
    prelucrare = reale.filter(stare_anaf='in_prelucrare').count()
    prim = DocumentSPV.objects.filter(
        firma=firma,
        tip__icontains='PRIMITA',
        data_creare__gte=timezone.now() - dt.timedelta(days=60),
    )
    luna = reale.filter(data_emitere__year=azi.year, data_emitere__month=azi.month)
    activitate = []
    for f in reale.select_related('client', 'serie').order_by('-data_emitere', '-id')[:6]:
        activitate.append({
            'data': f.data_emitere,
            'doc': f.numar_complet,
            'url': reverse('factura_detaliu', args=[f.pk]),
            'partener': f.client.denumire,
            'suma': f.total,
            'emisa': f.emisa,
            'stare_anaf': f.stare_anaf,
            'sub': f'emisă {f.data_emitere:%d.%m.%Y}',
        })
    for d in prim.order_by('-data_creare')[:6]:
        data = d.data_emitere or d.data_creare.date()
        activitate.append({
            'data': data,
            'doc': d.numar_factura or d.id_anaf,
            'url': reverse('efactura:document_detaliu', args=[d.pk]),
            'partener': d.furnizor_nume or d.cif_emitent,
            'suma': d.valoare_totala,
            'emisa': None,
            'stare_anaf': None,
            'sub': f'primită {data:%d.%m.%Y}',
        })
    activitate.sort(key=lambda x: x['data'], reverse=True)
    leg = AnafTokenFirma.objects.filter(firma=firma).select_related('token', 'token__oauth_app').first()
    leg_data = None
    if leg:
        avert = leg.token.avertizare_reautorizare
        leg_data = {
            'accessValid': leg.token.access_valid(),
            'serial': leg.token.serial_certificat or '?',
            'stareAccesDisplay': leg.get_stare_acces_display(),
            'refreshExpira': leg.token.refresh_expira_la.isoformat() if leg.token.refresh_expira_la else None,
            'zilePanaLaReautorizare': leg.token.zile_pana_la_reautorizare(),
            'avertizare': avert[1] if avert else None,
        }
    alerte_c = alerte_contracte(firma, azi=azi)
    return inertia_render(request, 'Facturare/Dashboard', {
        'aziStr': date_format(azi, 'l, j F Y').capitalize(),
        'lunaNume': date_format(azi, 'F').lower(),
        'de_trimis': [
            {
                'id': f.pk,
                'numar_complet': f.numar_complet,
                'client': f.client.denumire,
                'total': str(f.total),
                'moneda': f.moneda,
                'stare_anaf': f.stare_anaf,
            }
            for f in de_trimis
        ],
        'contracte_expira': [
            {
                'id': c.pk,
                'numar': c.numar,
                'partener': c.partener_afisat,
                'data_sfarsit': c.data_sfarsit.isoformat() if c.data_sfarsit else None,
                'zile': (c.data_sfarsit - azi).days if c.data_sfarsit else None,
            }
            for c in alerte_c['expira'][:5]
        ],
        'contracte_facturare': [
            {
                'id': c.pk,
                'numar': c.numar,
                'partener': c.partener_afisat,
                'urmatoarea_facturare': c.urmatoarea_facturare.isoformat() if c.urmatoarea_facturare else None,
                'valoare': str(c.valoare) if c.valoare is not None else None,
                'moneda': c.moneda,
            }
            for c in alerte_c['de_facturat'][:5]
        ],
        'prelucrare': prelucrare,
        'primite_nr': prim.count(),
        'primite_suma': str(round(prim.aggregate(t=Sum('valoare_totala'))['t'] or 0, 2)),
        'emise_luna_nr': luna.count(),
        'emise_luna_suma': str(round(luna.aggregate(t=Sum('total'))['t'] or 0, 2)),
        'activitate': [
            {
                'doc': a['doc'],
                'url': a['url'],
                'partener': a['partener'],
                'suma': str(a['suma']) if a['suma'] is not None else None,
                'sub': a['sub'],
                'emisa': a['emisa'],
                'stare_anaf': a['stare_anaf'],
            }
            for a in activitate[:8]
        ],
        'leg': leg_data,
    })


# ── Clienți ────────────────────────────────────────────────────────────────

@firma_necesara
def clienti(request):
    q = request.GET.get('q', '').strip()
    qs = Client.objects.filter(firma=request.firma)
    if q:
        qs = qs.filter(Q(denumire__icontains=q) | Q(cif__icontains=q))
    return inertia_render(request, 'Facturare/Clienti', {
        'clienti': [
            {
                'id': c.pk,
                'denumire': c.denumire,
                'cif_tva': c.cif_tva,
                'oras': c.oras,
                'tip_display': c.get_tip_display(),
            }
            for c in qs
        ],
        'q': q,
    })


@firma_necesara
def client_form(request, pk=None):
    client = get_object_or_404(Client, pk=pk, firma=request.firma) if pk else None
    form = ClientForm(payload_querydict(request) if request.method == 'POST' else None, instance=client)
    if request.method == 'POST' and form.is_valid():
        c = form.save(commit=False)
        c.firma = request.firma
        c.save()
        messages.success(request, 'Client salvat.')
        return redirect('clienti')

    if request.method == 'POST':
        initial = {
            field: payload_dict(request).get(field, '')
            for field in ('tip', 'denumire', 'cif', 'platitor_tva', 'reg_com', 'adresa', 'oras', 'judet', 'tara', 'email', 'telefon')
        }
    elif client:
        initial = {
            'tip': client.tip,
            'denumire': client.denumire,
            'cif': client.cif,
            'platitor_tva': client.platitor_tva,
            'reg_com': client.reg_com,
            'adresa': client.adresa,
            'oras': client.oras,
            'judet': client.judet,
            'tara': client.tara,
            'email': client.email,
            'telefon': client.telefon,
        }
    else:
        initial = {
            'tip': 'juridica',
            'denumire': '',
            'cif': '',
            'platitor_tva': True,
            'reg_com': '',
            'adresa': '',
            'oras': '',
            'judet': 'RO-B',
            'tara': 'RO',
            'email': '',
            'telefon': '',
        }

    return inertia_render(request, 'Facturare/ClientForm', {
        'client': {'id': client.pk, 'denumire': client.denumire} if client else None,
        'initial': initial,
        'errors': form_errors(form) if request.method == 'POST' else {},
        'choices': {
            'tipuri': [[k, v] for k, v in Client.TIPURI],
            'judete': [[k, v] for k, v in JUDETE],
        },
    })


@firma_necesara
def client_cauta(request):
    """JSON: date client din ANAF (RO) / VIES (UE) după CUI / cod TVA."""
    r = verificare.cauta(request.GET.get('cif', ''))
    return JsonResponse({'ok': r.ok, 'gasit': r.gasit, 'eroare': r.eroare, 'date': r.date})


# ── Facturi ────────────────────────────────────────────────────────────────

@firma_necesara
def facturi(request):
    qs = Factura.objects.filter(firma=request.firma).select_related('client', 'serie')
    stare = request.GET.get('stare', '')
    if stare == 'ciorna':
        qs = qs.filter(emisa=False)
    elif stare:
        qs = qs.filter(emisa=True, stare_anaf=stare)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(client__denumire__icontains=q) | Q(client__cif__icontains=q))
    toate = Factura.objects.filter(firma=request.firma)
    nr = {r['stare_anaf']: r['n'] for r in toate.filter(emisa=True).values('stare_anaf').annotate(n=Count('id'))}
    nr['ciorna'] = toate.filter(emisa=False).count()
    return inertia_render(request, 'Facturare/Facturi', {
        'facturi': [
            {
                'id': f.pk,
                'numar_complet': f.numar_complet,
                'tip': f.tip,
                'mediu_trimitere': f.mediu_trimitere,
                'data_emitere': f.data_emitere.isoformat(),
                'client_denumire': f.client.denumire,
                'client_cif_tva': f.client.cif_tva,
                'emisa': f.emisa,
                'total': str(f.total),
                'moneda': f.moneda,
                'stare_anaf': f.stare_anaf,
                'id_incarcare': f.id_incarcare,
                'retrimitere_posibila': f.retrimitere_posibila,
            }
            for f in qs[:300]
        ],
        'stare': stare,
        'q': q,
        'nr': nr,
        'total': toate.count(),
    })


def _limiteaza_tva(firma, formset):
    """Firma neplătitoare de TVA: doar cota 0% (altfel UBL-ul ar fi respins la emitere)."""
    if firma.platitor_tva:
        return
    zero = [c for c in LinieFactura.COTE if c[0] == 0]
    for f in list(formset.forms) + [formset.empty_form]:
        f.fields['cota_tva'].choices = zero
        f.fields['cota_tva'].initial = 0
        f.initial['cota_tva'] = 0


def _factura_post_querydict(request, factura):
    """Convertește payload-ul JSON din Inertia într-un QueryDict compatibil cu FacturaForm + LinieFormSet."""
    if not (request.content_type and 'application/json' in request.content_type):
        return request.POST, request.POST
    data = payload_dict(request)
    qd = QueryDict(mutable=True)
    for k in ('tip', 'client', 'serie', 'data_emitere', 'data_scadenta', 'moneda', 'factura_origine', 'observatii'):
        v = data.get(k, '')
        qd[k] = '' if v is None else str(v)
    action = data.get('action')
    if action in ('emite', 'emite_trimite', 'salveaza'):
        qd[action] = '1'
    linii = data.get('linii') or []
    prefix = LinieFormSet.get_default_prefix()
    initial_count = factura.linii.count() if factura else 0
    qd[f'{prefix}-TOTAL_FORMS'] = str(len(linii))
    qd[f'{prefix}-INITIAL_FORMS'] = str(initial_count)
    qd[f'{prefix}-MIN_NUM_FORMS'] = '1'
    qd[f'{prefix}-MAX_NUM_FORMS'] = '1000'
    for idx, line in enumerate(linii):
        if not isinstance(line, dict):
            continue
        lid = line.get('id')
        qd[f'{prefix}-{idx}-id'] = '' if lid is None else str(lid)
        qd[f'{prefix}-{idx}-factura'] = str(factura.pk) if factura else ''
        for fk in ('denumire', 'um', 'cantitate', 'pret_unitar', 'cota_tva'):
            val = line.get(fk, '')
            qd[f'{prefix}-{idx}-{fk}'] = '' if val is None else str(val)
        if line.get('DELETE'):
            qd[f'{prefix}-{idx}-DELETE'] = 'on'
    return qd, qd


@firma_necesara
def factura_form(request, pk=None):
    import datetime as dt

    factura = get_object_or_404(Factura, pk=pk, firma=request.firma) if pk else None
    if factura and not factura.editabila:
        messages.error(request, 'Factura emisă nu mai poate fi modificată (emite o notă de credit).')
        return redirect('factura_detaliu', pk=pk)

    post_qd, action_data = _factura_post_querydict(request, factura) if request.method == 'POST' else (None, None)
    form = FacturaForm(post_qd, instance=factura, firma=request.firma)
    formset = LinieFormSet(post_qd, instance=factura)
    _limiteaza_tva(request.firma, formset)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.firma = request.firma
        formset = LinieFormSet(post_qd, instance=obj)
        _limiteaza_tva(request.firma, formset)
        if formset.is_valid():
            obj.save()
            formset.instance = obj
            formset.save()
            if 'emite' in action_data or 'emite_trimite' in action_data:
                try:
                    obj.emite()
                except ValueError as exc:
                    messages.error(request, str(exc))
                    return redirect('factura_edit', pk=obj.pk)
                messages.success(request, f'Factura {obj.numar_complet} a fost emisă.')
                if 'emite_trimite' in action_data:
                    ok, msg = trimitere.trimite(obj)
                    (messages.success if ok else messages.error)(request, msg)
                return redirect('factura_detaliu', pk=obj.pk)
            messages.success(request, 'Ciornă salvată.')
            return redirect('factura_edit', pk=obj.pk)

    from apps.efactura.services import token_vault

    impl = SerieFactura.objects.filter(firma=request.firma, implicita=True).first()
    default_cota = '21' if request.firma.platitor_tva else '0'
    if request.method == 'POST' and request.content_type and 'application/json' in request.content_type:
        body = payload_dict(request)
        initial_form = {
            k: '' if body.get(k) is None else str(body.get(k))
            for k in ('tip', 'client', 'serie', 'data_emitere', 'data_scadenta', 'moneda', 'factura_origine', 'observatii')
        }
        initial_lines = body.get('linii') or []
    elif factura:
        initial_form = {
            'tip': factura.tip,
            'client': str(factura.client_id),
            'serie': str(factura.serie_id),
            'data_emitere': factura.data_emitere.isoformat(),
            'data_scadenta': factura.data_scadenta.isoformat() if factura.data_scadenta else '',
            'moneda': factura.moneda,
            'factura_origine': str(factura.factura_origine_id) if factura.factura_origine_id else '',
            'observatii': factura.observatii,
        }
        initial_lines = [
            {
                'id': l.pk,
                'denumire': l.denumire,
                'um': l.um,
                'cantitate': str(l.cantitate),
                'pret_unitar': str(l.pret_unitar),
                'cota_tva': str(int(l.cota_tva)),
                'DELETE': False,
            }
            for l in factura.linii_ordonate()
        ]
    else:
        initial_form = {
            'tip': '380',
            'client': '',
            'serie': str(impl.pk) if impl else '',
            'data_emitere': dt.date.today().isoformat(),
            'data_scadenta': '',
            'moneda': 'RON',
            'factura_origine': '',
            'observatii': '',
        }
        initial_lines = [
            {'id': None, 'denumire': '', 'um': 'H87', 'cantitate': '1', 'pret_unitar': '', 'cota_tva': default_cota, 'DELETE': False},
            {'id': None, 'denumire': '', 'um': 'H87', 'cantitate': '1', 'pret_unitar': '', 'cota_tva': default_cota, 'DELETE': False},
            {'id': None, 'denumire': '', 'um': 'H87', 'cantitate': '1', 'pret_unitar': '', 'cota_tva': default_cota, 'DELETE': False},
        ]

    cote = (
        [[str(int(c[0])), c[1]] for c in LinieFactura.COTE]
        if request.firma.platitor_tva
        else [['0', '0%']]
    )
    line_errors = [form_errors(lf) for lf in formset.forms] if request.method == 'POST' else []
    non_form_error = str(formset.non_form_errors()[0]) if request.method == 'POST' and formset.non_form_errors() else ''

    return inertia_render(request, 'Facturare/FacturaForm', {
        'factura': {'id': factura.pk} if factura else None,
        'token_ok': token_vault.get_valid_token(request.firma) is not None,
        'initial': initial_form,
        'initialLines': initial_lines,
        'errors': form_errors(form) if request.method == 'POST' else {},
        'lineErrors': line_errors,
        'nonFormError': non_form_error,
        'choices': {
            'tipuri': [[k, v] for k, v in Factura.TIPURI],
            'clienti': [{'id': str(c.pk), 'label': str(c)} for c in Client.objects.filter(firma=request.firma)],
            'serii': [{'id': str(s.pk), 'label': s.serie} for s in SerieFactura.objects.filter(firma=request.firma)],
            'monede': [[k, v] for k, v in Factura.MONEDE],
            'origini': [
                {'id': str(f.pk), 'label': str(f)}
                for f in Factura.objects.filter(firma=request.firma, emisa=True, tip='380')
            ],
            'um': [[k, v] for k, v in LinieFactura.UM],
            'cote': cote,
        },
    })


@firma_necesara
def factura_detaliu(request, pk):
    factura = get_object_or_404(
        Factura.objects.select_related('client', 'serie', 'firma', 'factura_origine', 'contract'), pk=pk, firma=request.firma
    )
    calc = factura.calculeaza()
    return inertia_render(request, 'Facturare/FacturaDetaliu', {
        'f': {
            'id': factura.pk,
            'tip': factura.tip,
            'tip_display': factura.get_tip_display(),
            'numar_complet': factura.numar_complet,
            'emisa': factura.emisa,
            'stare_anaf': factura.stare_anaf,
            'mediu_trimitere': factura.mediu_trimitere,
            'moneda': factura.moneda,
            'data_emitere': factura.data_emitere.isoformat(),
            'data_scadenta': factura.data_scadenta.isoformat() if factura.data_scadenta else None,
            'client_denumire': factura.client.denumire,
            'client_cif_tva': factura.client.cif_tva,
            'factura_origine': (
                {'id': factura.factura_origine.pk, 'numar_complet': factura.factura_origine.numar_complet}
                if factura.factura_origine
                else None
            ),
            'contract': (
                {'id': factura.contract.pk, 'numar': factura.contract.numar}
                if factura.contract
                else None
            ),
            'erori_anaf': factura.erori_anaf,
            'id_incarcare': factura.id_incarcare,
            'id_descarcare': factura.id_descarcare,
            'trimisa_la': factura.trimisa_la.isoformat() if factura.trimisa_la else None,
            'verificata_la': factura.verificata_la.isoformat() if factura.verificata_la else None,
            'retrimitere_posibila': factura.retrimitere_posibila,
            'has_zip': bool(factura.zip_raspuns),
        },
        'calc': {
            'defalcare': [
                {'cota': str(int(d['cota'])), 'baza': str(d['baza']), 'tva': str(d['tva'])}
                for d in calc['defalcare']
            ],
            'fara_tva': str(calc['fara_tva']),
            'tva': str(calc['tva']),
            'total': str(calc['total']),
        },
        'linii': [
            {
                'id': l.pk,
                'denumire': l.denumire,
                'cantitate': str(l.cantitate),
                'um_display': l.get_um_display(),
                'pret_unitar': str(l.pret_unitar),
                'cota_tva': str(int(l.cota_tva)),
                'valoare_neta': str(l.valoare_neta),
            }
            for l in factura.linii_ordonate()
        ],
    })


@firma_necesara
@require_POST
def factura_sterge(request, pk):
    factura = get_object_or_404(Factura, pk=pk, firma=request.firma)
    if factura.emisa:
        messages.error(request, 'O factură emisă nu se șterge.')
        return redirect('factura_detaliu', pk=pk)
    factura.delete()
    messages.success(request, 'Ciornă ștearsă.')
    return redirect('facturi')


@firma_necesara
@require_POST
def factura_trimite(request, pk):
    factura = get_object_or_404(Factura, pk=pk, firma=request.firma)
    ok, msg = trimitere.trimite(factura)
    (messages.success if ok else messages.error)(request, msg)
    return redirect('factura_detaliu', pk=pk)


@firma_necesara
@require_POST
def factura_stare(request, pk):
    factura = get_object_or_404(Factura, pk=pk, firma=request.firma)
    ok, msg = trimitere.verifica_stare(factura)
    (messages.success if ok else messages.error)(request, msg)
    return redirect('factura_detaliu', pk=pk)


@firma_necesara
def factura_xml(request, pk):
    factura = get_object_or_404(Factura, pk=pk, firma=request.firma)
    try:
        xml = ubl.construieste_xml(factura)
    except ubl.EroareUBL as exc:
        raise Http404(str(exc))
    resp = HttpResponse(xml, content_type='application/xml')
    resp['Content-Disposition'] = f'attachment; filename="{factura.cod_fisier}.xml"'
    return resp


@firma_necesara
def factura_pdf(request, pk):
    factura = get_object_or_404(
        Factura.objects.select_related('firma', 'client', 'serie'), pk=pk, firma=request.firma
    )
    if factura.pdf_fisier:
        try:
            continut = factura.pdf_fisier.open('rb').read()
        except FileNotFoundError:
            continut = pdf.salveaza_pdf(factura)
    else:
        continut = pdf.salveaza_pdf(factura) if factura.emisa else pdf.construieste_pdf(factura)
    resp = HttpResponse(continut, content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="{pdf.nume_fisier(factura)}"'
    return resp


@firma_necesara
def factura_zip(request, pk):
    factura = get_object_or_404(Factura, pk=pk, firma=request.firma)
    if not factura.zip_raspuns:
        raise Http404('Nu există răspuns ANAF descărcat.')
    return FileResponse(
        factura.zip_raspuns.open('rb'),
        as_attachment=True,
        filename=f'{factura.cod_fisier}_anaf.zip',
    )
