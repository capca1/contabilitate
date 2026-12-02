import csv
import datetime as dt
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.banca.models import TranzactieBancara
from apps.banca.services import mapare as mp
from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, payload_dict, payload_querydict

from .forms import MiscareForm, ObligatieForm, PersoanaForm
from .models import (
    CATEGORII_BY_CODE,
    ROLURI,
    ROLURI_DICT,
    MiscareSold,
    ObligatiePersoana,
    Persoana,
    RolPersoana,
)
from .services import obligatii as sv_ob
from .services import solduri as sv


def _persoana(request, pk):
    return get_object_or_404(
        Persoana.objects.prefetch_related('roluri_definite'), pk=pk, firma=request.firma
    )


def _dec_or_none(val):
    if val in (None, ''):
        return None
    try:
        return Decimal(str(val).replace(',', '.').strip())
    except InvalidOperation:
        return None


def _date_or_none(val):
    if not val:
        return None
    try:
        return dt.date.fromisoformat(str(val))
    except ValueError:
        return None


def _salveaza_roluri(persoana: Persoana, body: dict):
    """Sincronizează `RolPersoana` din JSON-ul structurat (`roluri_config`) sau fallback din `roluri` text."""
    cfg = body.get('roluri_config')
    if isinstance(cfg, dict):
        for rcod, _ in ROLURI:
            item = cfg.get(rcod)
            if not isinstance(item, dict):
                continue
            activ = bool(item.get('activ'))
            existing = RolPersoana.objects.filter(persoana=persoana, rol=rcod).first()
            if activ:
                defaults = {
                    'activ': True,
                    'data_inceput': _date_or_none(item.get('data_inceput')),
                    'data_sfarsit': _date_or_none(item.get('data_sfarsit')),
                    'nr_contract': str(item.get('nr_contract') or '')[:60],
                    'functie': str(item.get('functie') or '')[:120],
                    'remuneratie_bruta': _dec_or_none(item.get('remuneratie_bruta')),
                    'functie_de_baza': bool(item.get('functie_de_baza', True)),
                    'procent_participare': _dec_or_none(item.get('procent_participare')),
                    'capital_subscris': _dec_or_none(item.get('capital_subscris')),
                    'observatii': str(item.get('observatii') or '')[:255],
                }
                RolPersoana.objects.update_or_create(persoana=persoana, rol=rcod, defaults=defaults)
            elif existing:
                existing.activ = False
                existing.save(update_fields=['activ'])
        persoana.sincronizeaza_roluri_text(save=True)
        return

    # Fallback pentru apeluri simple cu `roluri` text (ex. formulare legacy/teste)
    txt = str(body.get('roluri') or '').lower()
    if not txt:
        return
    detectate = []
    if 'salariat' in txt or 'angajat' in txt:
        detectate.append('salariat')
    if 'admin' in txt or 'mandat' in txt:
        detectate.append('administrator')
    if 'asociat' in txt or 'actionar' in txt or 'acționar' in txt:
        detectate.append('asociat')
    for rcod, _ in ROLURI:
        if rcod in detectate:
            RolPersoana.objects.update_or_create(persoana=persoana, rol=rcod, defaults={'activ': True})
        else:
            RolPersoana.objects.filter(persoana=persoana, rol=rcod).update(activ=False)
    persoana.sincronizeaza_roluri_text(save=True)


@firma_necesara
def lista(request):
    persoane_qs = list(
        Persoana.objects.filter(firma=request.firma).prefetch_related('roluri_definite')
    )
    persoane_data = []
    for p in persoane_qs:
        sr = sv.solduri_pe_roluri(p)
        rol_coduri = p.roluri_active()
        persoane_data.append({
            'id': p.pk,
            'nume': p.nume,
            'cnp': p.cnp,
            'activ': p.activ,
            'roluri': p.roluri_display(),
            'roluri_coduri': rol_coduri,
            'roluri_etichete': [ROLURI_DICT[r] for r in rol_coduri if r in ROLURI_DICT],
            'datorie_firma': str(sr['datorie_firma']),
            'de_recuperat': str(sr['de_recuperat']),
            'sold_total': str(sr['total']),
            'sectiuni': [
                {
                    'cod': sec['cod'],
                    'eticheta': sec['eticheta'],
                    'datorie_firma': str(sec['datorie_firma']),
                    'de_recuperat': str(sec['de_recuperat']),
                    'conturi': [
                        {
                            'cod': c['cod'],
                            'eticheta': c['eticheta'],
                            'cont_cod': c['cont_cod'],
                            'sold': str(c['sold']),
                            'nr': c['nr'],
                            'directie_label': c['directie_label'],
                        }
                        for c in sec['conturi']
                        if c['nr']
                    ],
                }
                for sec in sr['sectiuni']
                if any(c['nr'] for c in sec['conturi'])
            ],
            'categorii': [
                {
                    'cod': c['cod'],
                    'eticheta': c['eticheta'],
                    'cont_cod': c['cont_cod'],
                    'sold': str(c['sold']),
                    'nr': c['nr'],
                }
                for c in sr['categorii']
                if c['nr']
            ],
        })
    return inertia_render(request, 'Persoane/Lista', {
        'persoane': persoane_data,
        'nr_propuneri': len(sv.propuneri(request.firma)),
    })


def _roluri_config_initial(persoana: Persoana | None) -> dict:
    existing = {r.rol: r for r in persoana.roluri_definite.all()} if persoana else {}
    out = {}
    for rcod, _ in ROLURI:
        r = existing.get(rcod)
        out[rcod] = {
            'activ': bool(r and r.activ),
            'data_inceput': r.data_inceput.isoformat() if (r and r.data_inceput) else '',
            'data_sfarsit': r.data_sfarsit.isoformat() if (r and r.data_sfarsit) else '',
            'nr_contract': r.nr_contract if r else '',
            'functie': r.functie if r else '',
            'remuneratie_bruta': str(r.remuneratie_bruta) if (r and r.remuneratie_bruta is not None) else '',
            'functie_de_baza': r.functie_de_baza if r else True,
            'procent_participare': str(r.procent_participare) if (r and r.procent_participare is not None) else '',
            'capital_subscris': str(r.capital_subscris) if (r and r.capital_subscris is not None) else '',
            'observatii': r.observatii if r else '',
        }
    return out


@firma_necesara
def persoana_form(request, pk=None):
    p = _persoana(request, pk) if pk else None
    form = PersoanaForm(payload_querydict(request) if request.method == 'POST' else None, instance=p)
    body = payload_dict(request) if request.method == 'POST' else {}

    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.firma = request.firma
            obj.save()
            _salveaza_roluri(obj, body)
        messages.success(request, 'Persoană și roluri salvate.')
        return redirect('persoane:detaliu', pk=obj.pk)

    if request.method == 'POST':
        initial = {
            'nume': str(body.get('nume', '')),
            'cnp': str(body.get('cnp', '')),
            'alias': str(body.get('alias', '')),
            'iban': str(body.get('iban', '')),
            'activ': bool(body.get('activ', True))
            if isinstance(body.get('activ'), bool)
            else str(body.get('activ', 'on')) not in ('false', '0', ''),
            'roluri_config': body.get('roluri_config') or _roluri_config_initial(p),
        }
    elif p:
        initial = {
            'nume': p.nume,
            'cnp': p.cnp,
            'alias': p.alias,
            'iban': p.iban,
            'activ': p.activ,
            'roluri_config': _roluri_config_initial(p),
        }
    else:
        initial = {
            'nume': '',
            'cnp': '',
            'alias': '',
            'iban': '',
            'activ': True,
            'roluri_config': _roluri_config_initial(None),
        }

    return inertia_render(request, 'Persoane/Form', {
        'persoana': {'id': p.pk, 'nume': p.nume} if p else None,
        'initial': initial,
        'roluriMeta': [{'cod': k, 'eticheta': v} for k, v in ROLURI],
        'errors': form_errors(form) if request.method == 'POST' else {},
    })


@firma_necesara
def detaliu(request, pk):
    p = _persoana(request, pk)
    cat = request.GET.get('categorie', '')
    cat = cat if cat in CATEGORII_BY_CODE else ''
    rol_filtru = request.GET.get('rol', '')
    rol_filtru = rol_filtru if rol_filtru in ({k for k, _ in ROLURI} | {'general'}) else ''

    sr = sv.solduri_pe_roluri(p)
    prop = [x for x in sv.propuneri(request.firma) if x['persoana'] == p]
    registru = sv.registru(p, categorie=cat, rol=rol_filtru)
    permise = p.categorii_permise()
    roluri_active = p.roluri_active()

    tipuri_permise = [
        [cod, label]
        for cod, label in ObligatiePersoana.TIPURI
        if (
            ObligatiePersoana.TIP_ROL.get(cod) == 'general'
            or not roluri_active
            or ObligatiePersoana.TIP_ROL.get(cod) in roluri_active
        )
    ]

    roluri_objs = {r.rol: r for r in p.roluri_definite.filter(activ=True)}
    sal_brut_default = ''
    man_brut_default = ''
    if 'salariat' in roluri_objs and roluri_objs['salariat'].remuneratie_bruta is not None:
        sal_brut_default = str(roluri_objs['salariat'].remuneratie_bruta)
    if 'administrator' in roluri_objs and roluri_objs['administrator'].remuneratie_bruta is not None:
        man_brut_default = str(roluri_objs['administrator'].remuneratie_bruta)

    obligatii = [
        {
            'id': o.pk,
            'tip': o.tip,
            'tip_display': o.get_tip_display(),
            'rol': o.rol,
            'data': o.data.isoformat(),
            'luna_referinta': o.luna_referinta,
            'nr_document': o.nr_document,
            'descriere': o.descriere,
            'suma_bruta': str(o.suma_bruta),
            'cas': str(o.cas),
            'cass': str(o.cass),
            'impozit': str(o.impozit),
            'cam': str(o.cam),
            'avans_retinut': str(o.avans_retinut),
            'suma_neta': str(o.suma_neta),
            'linii_contabile': o.linii_contabile,
        }
        for o in p.obligatii.all()[:25]
    ]

    return inertia_render(request, 'Persoane/Detaliu', {
        'p': {
            'id': p.pk,
            'nume': p.nume,
            'cnp': p.cnp,
            'roluri': p.roluri_display(),
            'roluri_active': roluri_active,
            'roluri_etichete': [ROLURI_DICT[r] for r in roluri_active if r in ROLURI_DICT],
        },
        'sectiuni': [
            {
                'cod': sec['cod'],
                'eticheta': sec['eticheta'],
                'datorie_firma': str(sec['datorie_firma']),
                'de_recuperat': str(sec['de_recuperat']),
                'detalii': sec['detalii'],
                'conturi': [
                    {
                        'cod': c['cod'],
                        'eticheta': c['eticheta'],
                        'cont': c['cont'],
                        'cont_cod': c['cont_cod'],
                        'natura': c['natura'],
                        'sold': str(c['sold']),
                        'nr': c['nr'],
                        'descriere': c['descriere'],
                        'directie_label': c['directie_label'],
                    }
                    for c in sec['conturi']
                ],
            }
            for sec in sr['sectiuni']
        ],
        'solduri': [
            {
                'cod': c['cod'],
                'eticheta': c['eticheta'],
                'sold': str(c['sold']),
                'cont': c['cont'],
                'cont_cod': c['cont_cod'],
                'rol': c['rol'],
                'nr': c['nr'],
                'descriere': c['descriere'],
            }
            for c in sr['categorii']
        ],
        'datorie_firma': str(sr['datorie_firma']),
        'de_recuperat': str(sr['de_recuperat']),
        'total': str(sr['total']),
        'cat': cat,
        'rol_filtru': rol_filtru,
        'registru': [
            {
                'id': r['m'].pk,
                'data': r['m'].data.isoformat(),
                'rol': r['m'].rol_efectiv,
                'rol_display': ROLURI_DICT.get(r['m'].rol_efectiv, 'General'),
                'categorie_display': r['m'].get_categorie_display(),
                'cont_cod': r['m'].cont_contabil,
                'nota_contabila': r['m'].nota_contabila_implicita(),
                'descriere': r['m'].descriere,
                'suma': str(r['m'].suma),
                'sold': str(r['sold']),
                'obligatie_id': r['m'].obligatie_id,
                'tranzactie_id': r['m'].tranzactie_id,
                'tranzactie_banca': r['m'].tranzactie.cont.get_banca_display() if r['m'].tranzactie_id else None,
            }
            for r in registru
        ],
        'obligatii': obligatii,
        'propuneri': [
            {
                't_id': x['t'].pk,
                'data': x['t'].data.isoformat(),
                'contrapartida': x['t'].contrapartida,
                'descriere': x['t'].descriere,
                'referinta': x['t'].referinta,
                'banca': x['t'].cont.get_banca_display(),
                'suma': str(x['t'].suma),
                'motiv': x['motiv'],
                'categorie': x['categorie'],
            }
            for x in prop
        ],
        'categorii': [[c['cod'], f"{c['eticheta']} ({c['cont']})"] for c in permise],
        'miscareInitial': {
            'data': dt.date.today().isoformat(),
            'categorie': permise[0]['cod'] if permise else 'alte',
            'sens': '+',
            'suma': '',
            'descriere': '',
        },
        'sensuri': [[k, v] for k, v in MiscareForm.SENS],
        'tipuriObligatii': tipuri_permise,
        'moduriDecont': [[k, v] for k, v in ObligatiePersoana.TIP_DECONT_MOD],
        'brutDefaults': {
            'stat_salariu': sal_brut_default,
            'stat_mandat': man_brut_default,
        },
    })


@firma_necesara
@require_POST
def miscare_noua(request, pk):
    p = _persoana(request, pk)
    form = MiscareForm(payload_querydict(request))
    if form.is_valid():
        d = form.cleaned_data
        cat = d['categorie']
        if not p.permite_categorie(cat):
            meta = CATEGORII_BY_CODE.get(cat, {})
            messages.error(
                request,
                f'Categoria „{meta.get("eticheta", cat)}” nu este permisă pentru rolurile active ({p.roluri_display()}).',
            )
            return redirect('persoane:detaliu', pk=pk)
        semn = 1 if d['sens'] == '+' else -1
        meta = CATEGORII_BY_CODE[cat]
        MiscareSold.objects.create(
            firma=request.firma,
            persoana=p,
            data=d['data'],
            rol=meta['rol'],
            categorie=cat,
            suma=semn * d['suma'],
            descriere=d['descriere'],
            creat_de=request.user,
        )
        messages.success(request, 'Mișcare adăugată în sold.')
    else:
        messages.error(request, 'Verifică datele mișcării: ' + '; '.join(f'{k}: {v[0]}' for k, v in form.errors.items()))
    return redirect('persoane:detaliu', pk=pk)


@firma_necesara
@require_POST
def obligatie_noua(request, pk):
    p = _persoana(request, pk)
    form = ObligatieForm(payload_querydict(request))
    if not form.is_valid():
        messages.error(
            request,
            'Verifică datele obligației: ' + '; '.join(f'{k}: {v[0]}' for k, v in form.errors.items()),
        )
        return redirect('persoane:detaliu', pk=pk)

    d = form.cleaned_data
    try:
        ob = sv_ob.inregistreaza_obligatie(
            firma=request.firma,
            persoana=p,
            tip=d['tip'],
            data=d['data'],
            suma_bruta=d['suma_bruta'],
            luna_referinta=d.get('luna_referinta') or '',
            nr_document=d.get('nr_document') or '',
            descriere=d.get('descriere') or '',
            cas=d.get('cas'),
            cass=d.get('cass'),
            impozit=d.get('impozit'),
            cam=d.get('cam'),
            cota_impozit=d.get('cota_impozit') if d.get('cota_impozit') is not None else Decimal('10'),
            avans_retinut=d.get('avans_retinut') or Decimal('0'),
            mod_decont=d.get('mod_decont') or 'justifica_avans',
            user=request.user,
        )
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'{ob.get_tip_display()} înregistrat (net {ob.suma_neta:.2f} RON).')
    return redirect('persoane:detaliu', pk=pk)


@firma_necesara
@require_POST
def obligatie_sterge(request, pk):
    ob = get_object_or_404(ObligatiePersoana, pk=pk, firma=request.firma)
    pid = ob.persoana_id
    ob.delete()
    messages.success(request, 'Obligație și mișcările generate șterse.')
    return redirect('persoane:detaliu', pk=pid)


@firma_necesara
@require_POST
def miscare_sterge(request, pk):
    m = get_object_or_404(MiscareSold, pk=pk, firma=request.firma)
    if m.tranzactie_id:
        messages.error(request, 'Mișcarea vine dintr-o tranzacție bancară: desfaci alocarea din pagina tranzacției.')
    elif m.obligatie_id:
        messages.error(request, 'Mișcarea aparține unei obligații contabile: șterge obligația sursă.')
    else:
        m.delete()
        messages.success(request, 'Mișcare ștearsă.')
    return redirect('persoane:detaliu', pk=m.persoana_id)


def _alocari_din_post(qd, t):
    """[(categorie, sumă)] din câmpurile `cat_<cod>` sau fallback pe `categorie`."""
    out = []
    for cod in CATEGORII_BY_CODE:
        v = mp.parse_suma(qd.get(f'cat_{cod}', ''))
        if v:
            out.append((cod, v))
    if not out and qd.get('categorie'):
        out.append((qd['categorie'], abs(t.suma)))
    return out


@firma_necesara
@require_POST
def aloca_tranzactie(request, pk):
    """Alocă o tranzacție bancară unei persoane, pe una sau mai multe categorii permise de roluri."""
    t = get_object_or_404(TranzactieBancara, pk=pk, firma=request.firma)
    qd = payload_querydict(request)
    p = get_object_or_404(
        Persoana.objects.prefetch_related('roluri_definite'), pk=qd.get('persoana'), firma=request.firma
    )
    try:
        sv.aloca_tranzactie(t, p, _alocari_din_post(qd, t), request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'Tranzacția a fost alocată către {p.nume}.')
    return redirect(qd.get('next') or 'banca:tranzactie', **({} if qd.get('next') else {'pk': pk}))


@firma_necesara
@require_POST
def desface_tranzactie(request, pk):
    t = get_object_or_404(TranzactieBancara, pk=pk, firma=request.firma)
    sv.desface_tranzactie(t)
    messages.success(request, 'Alocarea către persoană a fost desfăcută.')
    nxt = payload_dict(request).get('next')
    return redirect(nxt or 'banca:tranzactie', **({} if nxt else {'pk': pk}))


@firma_necesara
@require_POST
def confirma_propuneri(request, pk):
    """Confirmă propunerile selectate (`t` = id tranzacție) cu categoria propusă; fără selecție = toate ale persoanei."""
    p = _persoana(request, pk)
    qd = payload_querydict(request)
    alese = set(qd.getlist('t'))
    ok = esec = 0
    for x in sv.propuneri(request.firma):
        if x['persoana'] != p or (alese and str(x['t'].pk) not in alese):
            continue
        cat = qd.get(f'cat_{x["t"].pk}') or x['categorie']
        try:
            sv.aloca_tranzactie(x['t'], p, [(cat, abs(x['t'].suma))], request.user)
            ok += 1
        except ValueError:
            esec += 1
    messages.success(request, f'Alocate: {ok}' + (f', refuzate: {esec}' if esec else '') + '.')
    return redirect('persoane:detaliu', pk=pk)


@firma_necesara
def export_csv(request, pk):
    p = _persoana(request, pk)
    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="sold_{p.pk}.csv"'
    resp.write('\ufeff')
    w = csv.writer(resp, delimiter=';')
    w.writerow([
        'Data', 'Rol', 'Cont', 'Categorie', 'Descriere',
        'Suma (+ crește datoria firmei / − scade sau de justificat)', 'Sold curent', 'Nota contabilă', 'Sursa',
    ])
    for r in sv.registru(p):
        m = r['m']
        sursa = (
            f'extras {m.tranzactie.cont.iban}'
            if m.tranzactie_id
            else (m.obligatie.get_tip_display() if m.obligatie_id else 'manual')
        )
        w.writerow([
            m.data.isoformat(),
            ROLURI_DICT.get(m.rol_efectiv, 'General'),
            m.cont_contabil,
            m.get_categorie_display(),
            m.descriere,
            m.suma,
            r['sold'],
            m.nota_contabila_implicita(),
            sursa,
        ])
    return resp
