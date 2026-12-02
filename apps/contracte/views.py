import datetime as dt
import json
import mimetypes
from decimal import Decimal

from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404, QueryDict
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.facturare.models import Client, Factura, LinieFactura
from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, payload_dict

from .forms import ActAditionalForm, ContractForm, LinieContractFormSet
from .models import ActAditional, Contract
from .services import alerte_contracte, calculeaza_urmatoarea_data, genereaza_factura

ALLOWED_EXT = ('.pdf', '.jpg', '.jpeg', '.png', '.webp')
MAX_FILE_BYTES = 15 * 1024 * 1024


def _contract(request, pk):
    return get_object_or_404(
        Contract.objects.select_related('client', 'firma'), pk=pk, firma=request.firma
    )


def _valid_upload(f):
    if not f:
        return None
    name = (f.name or '').lower()
    if not name.endswith(ALLOWED_EXT):
        raise ValueError('Format neacceptat (acceptăm PDF sau imagini JPG/PNG/WEBP).')
    if f.size > MAX_FILE_BYTES:
        raise ValueError('Fișierul depășește limita de 15 MB.')
    return f


def _serialize_contract_row(c: Contract, azi: dt.date) -> dict:
    zile = (c.data_sfarsit - azi).days if c.data_sfarsit and c.stare == 'activ' else None
    expira = zile is not None and zile <= c.zile_preaviz
    scadent = (
        c.directie == 'client'
        and c.stare == 'activ'
        and c.periodicitate != 'unic'
        and c.urmatoarea_facturare is not None
        and c.urmatoarea_facturare <= azi
    )
    return {
        'id': c.pk,
        'directie': c.directie,
        'directie_display': c.get_directie_display(),
        'numar': c.numar,
        'data_incheiere': c.data_incheiere.isoformat(),
        'data_sfarsit': c.data_sfarsit.isoformat() if c.data_sfarsit else None,
        'prelungire_automata': c.prelungire_automata,
        'stare': c.stare,
        'stare_display': c.get_stare_display(),
        'partener': c.partener_afisat,
        'cif': c.cif_afisat,
        'client_id': c.client_id,
        'obiect': c.obiect,
        'valoare': str(c.valoare) if c.valoare is not None else None,
        'moneda': c.moneda,
        'periodicitate': c.periodicitate,
        'periodicitate_display': c.get_periodicitate_display(),
        'urmatoarea_facturare': c.urmatoarea_facturare.isoformat() if c.urmatoarea_facturare else None,
        'zile_expirare': zile,
        'expira_curand': expira,
        'scadent_facturare': scadent,
        'has_fisier': bool(c.fisier),
    }


@firma_necesara
def lista(request):
    azi = dt.date.today()
    qs = Contract.objects.filter(firma=request.firma).select_related('client')
    tab = request.GET.get('tab', '')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(numar__icontains=q)
            | Q(partener_nume__icontains=q)
            | Q(partener_cif__icontains=q)
            | Q(obiect__icontains=q)
            | Q(client__denumire__icontains=q)
        )

    toate = list(qs)
    alerte = alerte_contracte(request.firma, azi=azi)
    expira_ids = {c.pk for c in alerte['expira']}
    fact_ids = {c.pk for c in alerte['de_facturat']}

    if tab == 'client':
        filtrate = [c for c in toate if c.directie == 'client']
    elif tab == 'furnizor':
        filtrate = [c for c in toate if c.directie == 'furnizor']
    elif tab == 'expira':
        filtrate = [c for c in toate if c.pk in expira_ids]
    elif tab == 'de_facturat':
        filtrate = [c for c in toate if c.pk in fact_ids]
    else:
        tab = ''
        filtrate = toate

    all_firma = list(Contract.objects.filter(firma=request.firma))
    stat = {
        'total': len(all_firma),
        'active': sum(1 for c in all_firma if c.stare == 'activ'),
        'clienti': sum(1 for c in all_firma if c.directie == 'client'),
        'furnizori': sum(1 for c in all_firma if c.directie == 'furnizor'),
        'expira': len(expira_ids),
        'de_facturat': len(fact_ids),
    }

    return inertia_render(request, 'Contracte/Lista', {
        'contracte': [_serialize_contract_row(c, azi) for c in filtrate],
        'tab': tab,
        'q': q,
        'stat': stat,
    })


def _contract_post_querydict(request, contract):
    """Convertește JSON sau FormData (cu `linii_json`) într-un QueryDict pentru ContractForm + LinieContractFormSet."""
    if not (request.content_type and 'application/json' in request.content_type):
        if 'linii-TOTAL_FORMS' in request.POST:
            return request.POST, request.POST.get('linii_json', '')
        data = dict(request.POST.items())
        linii_raw = request.POST.get('linii_json', '[]')
        try:
            linii = json.loads(linii_raw) if linii_raw else []
        except ValueError:
            linii = []
    else:
        data = payload_dict(request)
        linii = data.get('linii') or []

    qd = QueryDict(mutable=True)
    for k in (
        'directie',
        'numar',
        'data_incheiere',
        'data_inceput',
        'data_sfarsit',
        'zile_preaviz',
        'stare',
        'client',
        'partener_nume',
        'partener_cif',
        'obiect',
        'valoare',
        'moneda',
        'periodicitate',
        'zi_facturare',
        'termen_plata_zile',
        'urmatoarea_facturare',
        'observatii',
    ):
        v = data.get(k, '')
        qd[k] = '' if v is None else str(v)

    pa = data.get('prelungire_automata')
    if pa in (True, 'true', 'True', 'on', '1'):
        qd['prelungire_automata'] = 'on'

    prefix = LinieContractFormSet.get_default_prefix()
    # Ignoră liniile complet goale fără id, ca în factura_form
    linii_clean = [
        l for l in linii
        if isinstance(l, dict) and (l.get('id') or l.get('denumire') or l.get('pret_unitar'))
    ]
    initial_count = contract.linii.count() if contract else 0
    qd[f'{prefix}-TOTAL_FORMS'] = str(len(linii_clean))
    qd[f'{prefix}-INITIAL_FORMS'] = str(initial_count)
    qd[f'{prefix}-MIN_NUM_FORMS'] = '0'
    qd[f'{prefix}-MAX_NUM_FORMS'] = '1000'
    for idx, line in enumerate(linii_clean):
        lid = line.get('id')
        qd[f'{prefix}-{idx}-id'] = '' if lid is None else str(lid)
        qd[f'{prefix}-{idx}-contract'] = str(contract.pk) if contract else ''
        for fk in ('denumire', 'um', 'cantitate', 'pret_unitar', 'cota_tva'):
            val = line.get(fk, '')
            qd[f'{prefix}-{idx}-{fk}'] = '' if val is None else str(val)
        if line.get('DELETE'):
            qd[f'{prefix}-{idx}-DELETE'] = 'on'
    return qd, linii_clean


def _limiteaza_tva_contract(firma, formset):
    if firma.platitor_tva:
        return
    zero = [c for c in LinieFactura.COTE if c[0] == 0]
    for f in list(formset.forms) + [formset.empty_form]:
        f.fields['cota_tva'].choices = zero
        f.fields['cota_tva'].initial = 0
        f.initial['cota_tva'] = 0


@firma_necesara
def contract_form(request, pk=None):
    contract = _contract(request, pk) if pk else None
    post_qd, submitted_lines = (
        _contract_post_querydict(request, contract) if request.method == 'POST' else (None, [])
    )
    form = ContractForm(post_qd, instance=contract, firma=request.firma)
    formset = LinieContractFormSet(post_qd, instance=contract)
    _limiteaza_tva_contract(request.firma, formset)

    fisier_nou = None
    file_error = ''
    if request.method == 'POST' and 'fisier' in request.FILES:
        try:
            fisier_nou = _valid_upload(request.FILES['fisier'])
        except ValueError as exc:
            file_error = str(exc)

    if request.method == 'POST' and not file_error and form.is_valid():
        obj = form.save(commit=False)
        obj.firma = request.firma
        if (
            obj.directie == 'client'
            and obj.periodicitate != 'unic'
            and obj.urmatoarea_facturare is None
        ):
            baza = obj.data_inceput or obj.data_incheiere
            obj.urmatoarea_facturare = calculeaza_urmatoarea_data(
                baza, obj.periodicitate, obj.zi_facturare
            ) or baza
        formset = LinieContractFormSet(post_qd, instance=obj)
        _limiteaza_tva_contract(request.firma, formset)
        if formset.is_valid():
            if fisier_nou:
                if obj.fisier:
                    obj.fisier.delete(save=False)
                obj.fisier = fisier_nou
                obj.nume_fisier = fisier_nou.name[:255]
            obj.save()
            formset.instance = obj
            formset.save()
            messages.success(request, 'Contract salvat.')
            return redirect('contracte:detaliu', pk=obj.pk)

    default_cota = '21' if request.firma.platitor_tva else '0'
    if request.method == 'POST':
        src = post_qd
        initial_form = {
            'directie': src.get('directie', 'client'),
            'numar': src.get('numar', ''),
            'data_incheiere': src.get('data_incheiere', ''),
            'data_inceput': src.get('data_inceput', ''),
            'data_sfarsit': src.get('data_sfarsit', ''),
            'prelungire_automata': 'prelungire_automata' in src,
            'zile_preaviz': src.get('zile_preaviz', '30'),
            'stare': src.get('stare', 'activ'),
            'client': src.get('client', ''),
            'partener_nume': src.get('partener_nume', ''),
            'partener_cif': src.get('partener_cif', ''),
            'obiect': src.get('obiect', ''),
            'valoare': src.get('valoare', ''),
            'moneda': src.get('moneda', 'RON'),
            'periodicitate': src.get('periodicitate', 'unic'),
            'zi_facturare': src.get('zi_facturare', '1'),
            'termen_plata_zile': src.get('termen_plata_zile', '15'),
            'urmatoarea_facturare': src.get('urmatoarea_facturare', ''),
            'observatii': src.get('observatii', ''),
        }
        initial_lines = submitted_lines or [
            {'id': None, 'denumire': '', 'um': 'MON', 'cantitate': '1', 'pret_unitar': '', 'cota_tva': default_cota, 'DELETE': False}
        ]
    elif contract:
        initial_form = {
            'directie': contract.directie,
            'numar': contract.numar,
            'data_incheiere': contract.data_incheiere.isoformat(),
            'data_inceput': contract.data_inceput.isoformat() if contract.data_inceput else '',
            'data_sfarsit': contract.data_sfarsit.isoformat() if contract.data_sfarsit else '',
            'prelungire_automata': contract.prelungire_automata,
            'zile_preaviz': str(contract.zile_preaviz),
            'stare': contract.stare,
            'client': str(contract.client_id) if contract.client_id else '',
            'partener_nume': contract.partener_nume,
            'partener_cif': contract.partener_cif,
            'obiect': contract.obiect,
            'valoare': str(contract.valoare) if contract.valoare is not None else '',
            'moneda': contract.moneda,
            'periodicitate': contract.periodicitate,
            'zi_facturare': str(contract.zi_facturare),
            'termen_plata_zile': str(contract.termen_plata_zile),
            'urmatoarea_facturare': contract.urmatoarea_facturare.isoformat() if contract.urmatoarea_facturare else '',
            'observatii': contract.observatii,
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
            for l in contract.linii.all()
        ]
    else:
        initial_form = {
            'directie': 'client',
            'numar': '',
            'data_incheiere': dt.date.today().isoformat(),
            'data_inceput': dt.date.today().isoformat(),
            'data_sfarsit': '',
            'prelungire_automata': False,
            'zile_preaviz': '30',
            'stare': 'activ',
            'client': '',
            'partener_nume': '',
            'partener_cif': '',
            'obiect': '',
            'valoare': '',
            'moneda': 'RON',
            'periodicitate': 'unic',
            'zi_facturare': '1',
            'termen_plata_zile': '15',
            'urmatoarea_facturare': '',
            'observatii': '',
        }
        initial_lines = []

    cote = (
        [[str(int(c[0])), c[1]] for c in LinieFactura.COTE]
        if request.firma.platitor_tva
        else [['0', '0%']]
    )
    errors = form_errors(form) if request.method == 'POST' else {}
    if file_error:
        errors['fisier'] = file_error
    line_errors = [form_errors(lf) for lf in formset.forms] if request.method == 'POST' else []

    return inertia_render(request, 'Contracte/Form', {
        'contract': (
            {
                'id': contract.pk,
                'numar': contract.numar,
                'nume_fisier': contract.nume_fisier,
                'has_fisier': bool(contract.fisier),
            }
            if contract
            else None
        ),
        'initial': initial_form,
        'initialLines': initial_lines,
        'errors': errors,
        'lineErrors': line_errors,
        'choices': {
            'directii': [[k, v] for k, v in Contract.DIRECTII],
            'stari': [[k, v] for k, v in Contract.STARI],
            'periodicitati': [[k, v] for k, v in Contract.PERIODICITATI],
            'monede': [[k, v] for k, v in Factura.MONEDE],
            'clienti': [{'id': str(c.pk), 'label': str(c)} for c in Client.objects.filter(firma=request.firma)],
            'um': [[k, v] for k, v in LinieFactura.UM],
            'cote': cote,
        },
    })


@firma_necesara
def detaliu(request, pk):
    c = _contract(request, pk)
    calc = c.calculeaza_total_linii()
    facturi = c.facturi.select_related('serie', 'client').order_by('-data_emitere', '-id')[:20]
    acte = c.acte_aditionale.all()
    fname = (c.nume_fisier or (c.fisier.name if c.fisier else '')).lower()

    return inertia_render(request, 'Contracte/Detaliu', {
        'c': {
            'id': c.pk,
            'directie': c.directie,
            'directie_display': c.get_directie_display(),
            'numar': c.numar,
            'data_incheiere': c.data_incheiere.isoformat(),
            'data_inceput': c.data_inceput.isoformat() if c.data_inceput else None,
            'data_sfarsit': c.data_sfarsit.isoformat() if c.data_sfarsit else None,
            'prelungire_automata': c.prelungire_automata,
            'zile_preaviz': c.zile_preaviz,
            'zile_expirare': c.zile_pana_la_expirare,
            'expira_curand': c.expira_curand,
            'scadent_facturare': c.scadent_facturare,
            'stare': c.stare,
            'stare_display': c.get_stare_display(),
            'partener': c.partener_afisat,
            'cif': c.cif_afisat,
            'client_id': c.client_id,
            'obiect': c.obiect,
            'valoare': str(c.valoare) if c.valoare is not None else None,
            'moneda': c.moneda,
            'periodicitate': c.periodicitate,
            'periodicitate_display': c.get_periodicitate_display(),
            'zi_facturare': c.zi_facturare,
            'termen_plata_zile': c.termen_plata_zile,
            'ultima_facturare': c.ultima_facturare.isoformat() if c.ultima_facturare else None,
            'urmatoarea_facturare': c.urmatoarea_facturare.isoformat() if c.urmatoarea_facturare else None,
            'observatii': c.observatii,
            'has_fisier': bool(c.fisier),
            'nume_fisier': c.nume_fisier,
            'is_pdf': fname.endswith('.pdf'),
            'is_image': fname.endswith(('.jpg', '.jpeg', '.png', '.webp')),
        },
        'linii': [
            {
                'id': l.pk,
                'denumire': l.denumire,
                'um_display': l.get_um_display(),
                'cantitate': str(l.cantitate),
                'pret_unitar': str(l.pret_unitar),
                'cota_tva': str(int(l.cota_tva)),
                'valoare_neta': str(l.valoare_neta),
            }
            for l in c.linii.all()
        ],
        'calc': {
            'fara_tva': str(calc['fara_tva']),
            'tva': str(calc['tva']),
            'total': str(calc['total']),
        },
        'acte': [
            {
                'id': a.pk,
                'numar': a.numar,
                'data': a.data.isoformat(),
                'descriere': a.descriere,
                'has_fisier': bool(a.fisier),
                'nume_fisier': a.nume_fisier,
            }
            for a in acte
        ],
        'facturi': [
            {
                'id': f.pk,
                'numar_complet': f.numar_complet,
                'data_emitere': f.data_emitere.isoformat(),
                'total': str(f.total),
                'moneda': f.moneda,
                'emisa': f.emisa,
                'stare_anaf': f.stare_anaf,
            }
            for f in facturi
        ],
    })


@firma_necesara
def fisier(request, pk):
    c = _contract(request, pk)
    if not c.fisier:
        raise Http404('Contractul nu are fișier atașat.')
    tip = mimetypes.guess_type(c.nume_fisier or c.fisier.name)[0] or 'application/octet-stream'
    return FileResponse(c.fisier.open('rb'), content_type=tip, filename=c.nume_fisier or None)


@firma_necesara
@require_POST
def sterge(request, pk):
    c = _contract(request, pk)
    if c.fisier:
        c.fisier.delete(save=False)
    for a in c.acte_aditionale.all():
        if a.fisier:
            a.fisier.delete(save=False)
    c.delete()
    messages.success(request, 'Contract șters.')
    return redirect('contracte:lista')


@firma_necesara
@require_POST
def schimba_stare(request, pk):
    c = _contract(request, pk)
    stare = payload_dict(request).get('stare')
    valid = {k for k, _ in Contract.STARI}
    if stare not in valid:
        messages.error(request, 'Stare invalidă.')
    else:
        c.stare = stare
        c.save(update_fields=['stare', 'actualizat_la'])
        messages.success(request, f'Starea contractului a fost schimbată în „{c.get_stare_display()}".')
    return redirect('contracte:detaliu', pk=pk)


@firma_necesara
@require_POST
def genereaza_factura_view(request, pk):
    c = _contract(request, pk)
    body = payload_dict(request)
    emite_direct = bool(body.get('emite') in (True, 'true', '1', 'on'))
    data_str = body.get('data_emitere')
    data_em = None
    if data_str:
        try:
            data_em = dt.date.fromisoformat(str(data_str))
        except ValueError:
            pass
    try:
        f = genereaza_factura(c, data_emitere=data_em, emite_direct=emite_direct)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('contracte:detaliu', pk=pk)

    if emite_direct:
        messages.success(request, f'Factura {f.numar_complet} a fost emisă din contract.')
        return redirect('factura_detaliu', pk=f.pk)
    messages.success(request, 'Ciornă de factură creată din contract.')
    return redirect('factura_edit', pk=f.pk)


@firma_necesara
@require_POST
def act_nou(request, pk):
    c = _contract(request, pk)
    form = ActAditionalForm(request.POST, request.FILES)
    fisier_act = None
    if 'fisier' in request.FILES:
        try:
            fisier_act = _valid_upload(request.FILES['fisier'])
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect('contracte:detaliu', pk=pk)
    if form.is_valid():
        act = form.save(commit=False)
        act.contract = c
        if fisier_act:
            act.fisier = fisier_act
            act.nume_fisier = fisier_act.name[:255]
        act.save()
        messages.success(request, f'Act adițional {act.numar} adăugat.')
    else:
        messages.error(request, 'Completează numărul și data actului adițional.')
    return redirect('contracte:detaliu', pk=pk)


@firma_necesara
def act_fisier(request, pk):
    act = get_object_or_404(ActAditional, pk=pk, contract__firma=request.firma)
    if not act.fisier:
        raise Http404('Actul adițional nu are fișier.')
    tip = mimetypes.guess_type(act.nume_fisier or act.fisier.name)[0] or 'application/octet-stream'
    return FileResponse(act.fisier.open('rb'), content_type=tip, filename=act.nume_fisier or None)


@firma_necesara
@require_POST
def act_sterge(request, pk):
    act = get_object_or_404(ActAditional, pk=pk, contract__firma=request.firma)
    cid = act.contract_id
    if act.fisier:
        act.fisier.delete(save=False)
    act.delete()
    messages.success(request, 'Act adițional șters.')
    return redirect('contracte:detaliu', pk=cid)
