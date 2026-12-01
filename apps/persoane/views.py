import csv
import datetime as dt

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.banca.models import TranzactieBancara
from apps.banca.services import mapare as mp
from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, payload_dict, payload_querydict

from .forms import MiscareForm, PersoanaForm
from .models import CATEGORII, MiscareSold, Persoana
from .services import solduri as sv


def _persoana(request, pk):
    return get_object_or_404(Persoana, pk=pk, firma=request.firma)


@firma_necesara
def lista(request):
    persoane_qs = list(Persoana.objects.filter(firma=request.firma))
    persoane_data = []
    for p in persoane_qs:
        s = sv.solduri(p)
        persoane_data.append({
            'id': p.pk,
            'nume': p.nume,
            'roluri': p.roluri,
            'sold_total': str(s['total']),
            'categorii': [
                {
                    'cod': c['cod'],
                    'eticheta': c['eticheta'],
                    'sold': str(c['sold']),
                    'nr': c['nr'],
                }
                for c in s['categorii']
                if c['nr']
            ],
        })
    return inertia_render(request, 'Persoane/Lista', {
        'persoane': persoane_data,
        'nr_propuneri': len(sv.propuneri(request.firma)),
    })


@firma_necesara
def persoana_form(request, pk=None):
    p = _persoana(request, pk) if pk else None
    form = PersoanaForm(payload_querydict(request) if request.method == 'POST' else None, instance=p)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.firma = request.firma
        obj.save()
        messages.success(request, 'Persoană salvată.')
        return redirect('persoane:detaliu', pk=obj.pk)

    body = payload_dict(request) if request.method == 'POST' else {}
    if request.method == 'POST':
        initial = {
            'nume': str(body.get('nume', '')),
            'roluri': str(body.get('roluri', '')),
            'alias': str(body.get('alias', '')),
            'iban': str(body.get('iban', '')),
            'activ': bool(body.get('activ', True)) if isinstance(body.get('activ'), bool) else str(body.get('activ', 'on')) not in ('false', '0', ''),
        }
    elif p:
        initial = {
            'nume': p.nume,
            'roluri': p.roluri,
            'alias': p.alias,
            'iban': p.iban,
            'activ': p.activ,
        }
    else:
        initial = {
            'nume': '',
            'roluri': '',
            'alias': '',
            'iban': '',
            'activ': True,
        }

    return inertia_render(request, 'Persoane/Form', {
        'persoana': {'id': p.pk, 'nume': p.nume} if p else None,
        'initial': initial,
        'errors': form_errors(form) if request.method == 'POST' else {},
    })


@firma_necesara
def detaliu(request, pk):
    p = _persoana(request, pk)
    cat = request.GET.get('categorie', '')
    cat = cat if cat in {c[0] for c in CATEGORII} else ''
    rez = sv.solduri(p)
    prop = [x for x in sv.propuneri(request.firma) if x['persoana'] == p]
    registru = sv.registru(p, cat)

    return inertia_render(request, 'Persoane/Detaliu', {
        'p': {'id': p.pk, 'nume': p.nume, 'roluri': p.roluri},
        'solduri': [
            {
                'cod': c['cod'],
                'eticheta': c['eticheta'],
                'sold': str(c['sold']),
                'cont': c['cont'],
                'nr': c['nr'],
                'descriere': c['descriere'],
            }
            for c in rez['categorii']
        ],
        'total': str(rez['total']),
        'cat': cat,
        'registru': [
            {
                'id': r['m'].pk,
                'data': r['m'].data.isoformat(),
                'categorie_display': r['m'].get_categorie_display(),
                'descriere': r['m'].descriere,
                'suma': str(r['m'].suma),
                'sold': str(r['sold']),
                'tranzactie_id': r['m'].tranzactie_id,
                'tranzactie_banca': r['m'].tranzactie.cont.get_banca_display() if r['m'].tranzactie_id else None,
            }
            for r in registru
        ],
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
        'categorii': [[c[0], c[1]] for c in CATEGORII],
        'miscareInitial': {
            'data': dt.date.today().isoformat(),
            'categorie': CATEGORII[0][0],
            'sens': '+',
            'suma': '',
            'descriere': '',
        },
        'sensuri': [[k, v] for k, v in MiscareForm.SENS],
    })


@firma_necesara
@require_POST
def miscare_noua(request, pk):
    p = _persoana(request, pk)
    form = MiscareForm(payload_querydict(request))
    if form.is_valid():
        d = form.cleaned_data
        semn = 1 if d['sens'] == '+' else -1
        MiscareSold.objects.create(
            firma=request.firma,
            persoana=p,
            data=d['data'],
            categorie=d['categorie'],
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
def miscare_sterge(request, pk):
    m = get_object_or_404(MiscareSold, pk=pk, firma=request.firma)
    if m.tranzactie_id:
        messages.error(request, 'Mișcarea vine dintr-o tranzacție bancară: desfaci alocarea din pagina tranzacției.')
    else:
        m.delete()
        messages.success(request, 'Mișcare ștearsă.')
    return redirect('persoane:detaliu', pk=m.persoana_id)


def _alocari_din_post(qd, t):
    """[(categorie, sumă)] din câmpurile `cat_<cod>` (sumă pe categorie); dacă nu e completat nimic, tot pe `categorie`."""
    out = []
    for cod, _, _, _ in CATEGORII:
        v = mp.parse_suma(qd.get(f'cat_{cod}', ''))
        if v:
            out.append((cod, v))
    if not out and qd.get('categorie'):
        out.append((qd['categorie'], abs(t.suma)))
    return out


@firma_necesara
@require_POST
def aloca_tranzactie(request, pk):
    """Alocă o tranzacție bancară unei persoane, pe una sau mai multe categorii."""
    t = get_object_or_404(TranzactieBancara, pk=pk, firma=request.firma)
    qd = payload_querydict(request)
    p = get_object_or_404(Persoana, pk=qd.get('persoana'), firma=request.firma)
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
    w.writerow(['Data', 'Categorie', 'Descriere', 'Suma (+ firma datorează / − persoana datorează)', 'Sold curent', 'Sursa'])
    for r in sv.registru(p):
        m = r['m']
        w.writerow([
            m.data.isoformat(),
            m.get_categorie_display(),
            m.descriere,
            m.suma,
            r['sold'],
            f'extras {m.tranzactie.cont.iban}' if m.tranzactie_id else 'manual',
        ])
    return resp
