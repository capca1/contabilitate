import datetime as dt

from django.contrib import messages
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db.models import Count, Max, Min, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.formats import date_format
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.dosar.models import DocumentContabil
from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import form_errors, page_meta, payload_dict, payload_querydict

from .models import ContBancar, ImportExtras, Potrivire, RegulaBanca, TranzactieBancara
from .services import alocare, citire, clasificare, importer, potrivire
from .services import mapare as mp


def _conturi(request):
    return ContBancar.objects.filter(firma=request.firma)


@firma_necesara
def acasa(request):
    conturi = list(
        _conturi(request).annotate(
            nr=Count('tranzactii'),
            de_la=Min('tranzactii__data'),
            pana_la=Max('tranzactii__data'),
            nepotrivite=Count(
                'tranzactii',
                filter=Q(tranzactii__stare__in=['nepotrivita', 'partiala'], tranzactii__suma__lt=0),
            ),
        )
    )
    conturi_data = []
    for c in conturi:
        ultima = c.tranzactii.exclude(sold__isnull=True).order_by('-data', '-ordine', '-id').first()
        conturi_data.append({
            'id': c.pk,
            'banca_display': c.get_banca_display(),
            'denumire': c.denumire,
            'iban': c.iban,
            'moneda': c.moneda,
            'de_la': c.de_la.isoformat() if c.de_la else None,
            'pana_la': c.pana_la.isoformat() if c.pana_la else None,
            'nr': c.nr,
            'nepotrivite': c.nepotrivite,
            'sold_curent': str(ultima.sold) if ultima else None,
        })
    tr = TranzactieBancara.objects.filter(firma=request.firma)
    importuri_qs = ImportExtras.objects.filter(firma=request.firma).select_related('cont')[:8]
    return inertia_render(request, 'Banca/Acasa', {
        'conturi': conturi_data,
        'importuri': [
            {
                'id': i.pk,
                'nume_original': i.nume_original,
                'creat_la': i.creat_la.isoformat(),
                'cont_banca': i.cont.get_banca_display() if i.cont else None,
                'stare': i.stare,
                'nr_noi': i.nr_noi,
            }
            for i in importuri_qs
        ],
        'total': tr.count(),
        'nepotrivite': tr.filter(stare='nepotrivita', suma__lt=0).count(),
        'neincasate': tr.filter(stare__in=['nepotrivita', 'partiala'], suma__gt=0).count(),
        'propuse': (
            Potrivire.objects.filter(
                tranzactie__firma=request.firma,
                confirmata=False,
                tranzactie__stare='nepotrivita',
            )
            .values('tranzactie')
            .distinct()
            .count()
        ),
    })


# ── Conturi ──────────────────────────────────────────────────────────────

@firma_necesara
def cont_form(request, pk=None):
    cont = get_object_or_404(ContBancar, pk=pk, firma=request.firma) if pk else None
    from .forms import ContForm

    form = ContForm(payload_querydict(request) if request.method == 'POST' else None, instance=cont)
    if request.method == 'POST' and form.is_valid():
        c = form.save(commit=False)
        c.firma = request.firma
        if ContBancar.objects.filter(firma=request.firma, iban=''.join(c.iban.split()).upper()).exclude(pk=c.pk).exists():
            form.add_error('iban', 'Acest IBAN există deja la firma activă.')
        else:
            c.save()
            messages.success(request, 'Cont salvat.')
            return redirect('banca:acasa')

    if request.method == 'POST':
        body = payload_dict(request)
        initial = {
            'banca': str(body.get('banca', 'revolut')),
            'iban': str(body.get('iban', '')),
            'moneda': str(body.get('moneda', 'RON')),
            'denumire': str(body.get('denumire', '')),
            'activ': bool(body.get('activ', True)) if isinstance(body.get('activ'), bool) else str(body.get('activ', 'on')) not in ('false', '0', ''),
        }
    elif cont:
        initial = {
            'banca': cont.banca,
            'iban': cont.iban,
            'moneda': cont.moneda,
            'denumire': cont.denumire,
            'activ': cont.activ,
        }
    else:
        initial = {
            'banca': 'revolut',
            'iban': '',
            'moneda': 'RON',
            'denumire': '',
            'activ': True,
        }

    return inertia_render(request, 'Banca/ContForm', {
        'cont': {'id': cont.pk, 'banca_display': cont.get_banca_display(), 'iban_scurt': cont.iban_scurt} if cont else None,
        'initial': initial,
        'errors': form_errors(form) if request.method == 'POST' else {},
        'banci': [[k, v] for k, v in ContBancar.BANCI],
    })


# ── Tranzacții (registrul unificat) ──────────────────────────────────────

def _filtreaza(request):
    qs = TranzactieBancara.objects.filter(firma=request.firma).select_related('cont')
    f = {k: request.GET.get(k, '').strip() for k in ('banca', 'cont', 'dir', 'stare', 'luna', 'q')}
    if f['banca']:
        qs = qs.filter(cont__banca=f['banca'])
    if f['cont'].isdigit():
        qs = qs.filter(cont_id=int(f['cont']))
    if f['dir'] == 'plati':
        qs = qs.filter(suma__lt=0)
    elif f['dir'] == 'incasari':
        qs = qs.filter(suma__gt=0)
    if f['stare'] == 'propuse':
        qs = qs.filter(stare='nepotrivita', potriviri__confirmata=False).distinct()
    elif f['stare']:
        qs = qs.filter(stare=f['stare'])
    if f['luna']:
        try:
            a, m = f['luna'].split('-')
            qs = qs.in_luna_contabila(dt.date(int(a), int(m), 1))
        except ValueError:
            pass
    if f['q']:
        qs = qs.filter(
            Q(descriere__icontains=f['q'])
            | Q(contrapartida__icontains=f['q'])
            | Q(referinta__icontains=f['q'])
            | Q(iban_contrapartida__icontains=f['q'])
        )
    return qs, f


@firma_necesara
def tranzactii(request):
    qs, f = _filtreaza(request)
    tot = qs.aggregate(inc=Sum('suma', filter=Q(suma__gt=0)), pla=Sum('suma', filter=Q(suma__lt=0)), n=Count('id'))
    pagina = Paginator(qs.prefetch_related('potriviri', 'miscari_sold__persoana'), 50).get_page(request.GET.get('p'))
    luni = TranzactieBancara.objects.filter(firma=request.firma).dates('data', 'month', order='DESC')

    items = []
    for t in pagina:
        et = t.etichete_potrivire
        first_unconfirmed = next((p.pk for p in t.potriviri.all() if not p.confirmata), None)
        items.append({
            'id': t.pk,
            'data': t.data.isoformat(),
            'data_efectuarii': t.data_efectuarii.isoformat() if t.data_efectuarii else None,
            'luna_diferita': t.luna_diferita,
            'banca_display': t.cont.get_banca_display(),
            'iban_scurt': t.cont.iban_scurt,
            'contrapartida': t.contrapartida,
            'descriere': t.descriere,
            'suma': str(t.suma),
            'moneda': t.moneda,
            'stare': t.stare,
            'stare_display': t.get_stare_display(),
            'nota': t.nota,
            'nealocat': str(t.nealocat),
            'etichete': [
                {'eticheta': p.eticheta, 'suma': str(p.suma), 'scor': p.scor}
                for p in et
            ],
            'miscari': [
                {'persoana_nume': m.persoana.nume, 'categorie_display': m.get_categorie_display()}
                for m in t.miscari_sold.all()[:2]
            ],
            'first_unconfirmed_id': first_unconfirmed,
        })

    return inertia_render(request, 'Banca/Tranzactii', {
        'items': items,
        'pagination': page_meta(pagina),
        'f': f,
        'tot': {
            'inc': str(tot['inc'] or 0),
            'pla': str(tot['pla'] or 0),
            'n': tot['n'],
        },
        'conturi': [
            {
                'id': str(c.pk),
                'label': f'{c.get_banca_display()} · {c.iban_scurt} · {c.moneda}',
            }
            for c in _conturi(request)
        ],
        'banci': [[k, v] for k, v in ContBancar.BANCI],
        'luni': [d.strftime('%Y-%m') for d in luni],
        'qs_str': '&'.join(f'{k}={v}' for k, v in f.items() if v),
    })


def _doc_url_for_potrivire(p):
    if p.document_spv_id:
        return reverse('efactura:document_detaliu', args=[p.document_spv_id])
    if p.factura_id:
        return reverse('factura_detaliu', args=[p.factura_id])
    if p.document_contabil_id:
        return reverse('dosar:document', args=[p.document_contabil_id])
    return None


@firma_necesara
def tranzactie(request, pk):
    t = get_object_or_404(TranzactieBancara.objects.select_related('cont'), pk=pk, firma=request.firma)
    alocari = list(t.potriviri.filter(confirmata=True))
    propuneri = list(t.potriviri.filter(confirmata=False)) if t.stare in ('nepotrivita', 'partiala') else []
    singure = [p for p in propuneri if not p.grup]
    pool, combos = [], []
    if t.stare in ('nepotrivita', 'partiala'):
        pool = alocare.pool(t)
        combos = potrivire.combinatii(t)
        sugerate = {c['id'] for combo in combos for c in combo}
        for p in pool:
            p['sugerat'] = p['id'] in sugerate

    from apps.persoane.models import CATEGORII_META as CAT_PERS_META, Persoana
    from apps.persoane.services import solduri as sv_pers

    persoane = list(
        Persoana.objects.filter(firma=request.firma, activ=True).prefetch_related('roluri_definite')
    )
    persoana_sug = sv_pers.persoana_pentru(t, persoane) if t.stare == 'nepotrivita' else None
    cat_sug, motiv_cat = sv_pers.propune_categorie(t, persoana_sug) if persoana_sug else ('', '')

    return inertia_render(request, 'Banca/Tranzactie', {
        't': {
            'id': t.pk,
            'data': t.data.isoformat(),
            'data_efectuarii': t.data_efectuarii.isoformat() if t.data_efectuarii else None,
            'luna_diferita': t.luna_diferita,
            'luna_efectuarii_label': date_format(t.data_efectuarii, 'F Y') if t.data_efectuarii else '',
            'luna_extras_label': date_format(t.data, 'F Y'),
            'suma': str(t.suma),
            'moneda': t.moneda,
            'stare': t.stare,
            'stare_display': t.get_stare_display(),
            'banca_display': t.cont.get_banca_display(),
            'iban': t.cont.iban,
            'sold': str(t.sold) if t.sold is not None else None,
            'contrapartida': t.contrapartida,
            'iban_contrapartida': t.iban_contrapartida,
            'cui_contrapartida': t.cui_contrapartida,
            'referinta': t.referinta,
            'tip': t.tip,
            'descriere': t.descriere,
            'nota': t.nota,
        },
        'alocari': [
            {
                'id': p.pk,
                'eticheta': p.eticheta,
                'motiv': p.motiv,
                'suma': str(p.suma),
                'doc_url': _doc_url_for_potrivire(p),
            }
            for p in alocari
        ],
        'propuneri_singure': [
            {'id': p.pk, 'eticheta': p.eticheta, 'scor': p.scor, 'motiv': p.motiv}
            for p in singure
        ],
        'combos': [
            [
                {
                    'id': c['id'],
                    'tip': c['tip'],
                    'obj_id': c['obj'].pk,
                    'eticheta': c['eticheta'],
                    'restant': f"{c['restant']:.2f}",
                }
                for c in combo
            ]
            for combo in combos
        ],
        'pool': [
            {
                'id': p['id'],
                'tip': p['tip'],
                'obj_id': p['obj'].pk,
                'eticheta': p['eticheta'],
                'data': p['data'].isoformat() if p.get('data') else None,
                'total': str(p['total']),
                'platit': str(p['platit']),
                'restant': f"{p['restant']:.2f}",
                'sugerat': bool(p.get('sugerat')),
            }
            for p in pool
        ],
        'alocat': str(alocare.alocat_tranzactie(t)),
        'nealocat': f'{alocare.nealocat(t):.2f}',
        'total_abs': str(abs(t.suma)),
        'miscari_pers': [
            {
                'persoana_id': m.persoana_id,
                'persoana_nume': m.persoana.nume,
                'categorie_display': f'{m.get_categorie_display()} ({m.cont_contabil})',
                'suma': str(m.suma),
            }
            for m in t.miscari_sold.select_related('persoana')
        ],
        'persoane': [
            {
                'id': str(p.pk),
                'nume': p.nume,
                'roluri': p.roluri_display(),
                'categorii': [[c['cod'], f"{c['eticheta']} ({c['cont']})"] for c in p.categorii_permise()],
                'cat_sug': sv_pers.propune_categorie(t, p)[0],
            }
            for p in persoane
        ],
        'persoana_sug': str(persoana_sug.pk) if persoana_sug else '',
        'persoana_sug_nume': persoana_sug.nume if persoana_sug else '',
        'cat_sug': cat_sug,
        'motiv_cat': motiv_cat,
        'categorii_pers': [[c['cod'], f"{c['eticheta']} ({c['cont']})"] for c in CAT_PERS_META],
    })


@firma_necesara
@require_POST
def aloca(request, pk):
    """Alocă suma tranzacției pe unul sau mai multe documente (selecție multiplă, sume parțiale)."""
    t = get_object_or_404(TranzactieBancara, pk=pk, firma=request.firma)
    qd = payload_querydict(request)
    alocari = []
    for ref in qd.getlist('doc'):
        tip, _, oid = ref.partition(':')
        if not oid.isdigit():
            continue
        suma = mp.parse_suma(qd.get(f'suma_{tip}_{oid}', ''))
        if suma is None:
            messages.error(request, 'Completează suma pentru fiecare document selectat.')
            return redirect('banca:tranzactie', pk=pk)
        alocari.append((tip, int(oid), suma))
    try:
        alocare.aloca(t, alocari, motiv='alocare manuală')
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('banca:tranzactie', pk=pk)
    t.refresh_from_db()
    messages.success(
        request,
        f'Alocat pe {len(alocari)} document(e).'
        + (
            f' Din tranzacție au rămas {alocare.nealocat(t):.2f} nealocați.'
            if t.stare == 'partiala'
            else ' Tranzacția este alocată integral.'
        ),
    )
    return redirect('banca:tranzactie', pk=pk)


@firma_necesara
@require_POST
def desface_alocare(request, pk):
    p = get_object_or_404(Potrivire.objects.select_related('tranzactie'), pk=pk, tranzactie__firma=request.firma)
    t = p.tranzactie
    alocare.desface_alocare(p)
    messages.success(request, 'Alocarea a fost desfăcută.')
    return redirect('banca:tranzactie', pk=t.pk)


@firma_necesara
@require_POST
def confirma_potrivire(request, pk):
    p = get_object_or_404(Potrivire.objects.select_related('tranzactie'), pk=pk, tranzactie__firma=request.firma)
    potrivire.confirma(p)
    messages.success(request, 'Potrivire confirmată; documentul a fost marcat ca plătit/încasat.')
    return redirect(payload_dict(request).get('next') or 'banca:tranzactii')


@firma_necesara
@require_POST
def marcheaza(request, pk):
    """Acțiuni pe tranzacție: fara_document (cu motiv), ignora, redeschide (desface potrivirea)."""
    t = get_object_or_404(TranzactieBancara, pk=pk, firma=request.firma)
    body = payload_dict(request)
    act = body.get('actiune')
    if act == 'fara_document':
        t.stare, t.nota = 'fara_document', str(body.get('nota', '')).strip()[:255] or 'nu există document'
        t.save(update_fields=['stare', 'nota'])
    elif act == 'ignora':
        t.stare, t.nota = 'ignorata', str(body.get('nota', '')).strip()[:255] or 'ignorată'
        t.save(update_fields=['stare', 'nota'])
    elif act == 'redeschide':
        if t.stare == 'asociat':
            from apps.persoane.services import solduri as sv_pers

            sv_pers.desface_tranzactie(t)
        else:
            alocare.desface(t)
        t.nota = ''
        t.save(update_fields=['nota'])
    return redirect(body.get('next') or 'banca:tranzactii')


@firma_necesara
@require_POST
def propune_toate(request):
    body = payload_dict(request)
    clasificare.clasifica(request.firma)
    n = potrivire.propune(TranzactieBancara.objects.filter(firma=request.firma, stare='nepotrivita'))
    if body.get('confirma_sigure'):
        c = potrivire.confirma_sigure(request.firma)
        messages.success(request, f'Propuneri noi: {n}. Confirmate automat (scor ≥ 90, candidat clar): {c}.')
    else:
        messages.success(request, f'Propuneri noi pentru {n} tranzacții.')
    return redirect(body.get('next') or 'banca:tranzactii')


# ── Import ───────────────────────────────────────────────────────────────

@firma_necesara
@require_POST
def incarca(request):
    f = request.FILES.get('fisier')
    if not f:
        messages.error(request, 'Alege un fișier .csv sau .xlsx.')
        return redirect('banca:acasa')
    continut = f.read()
    h = importer.hash_continut(continut)
    deja = ImportExtras.objects.filter(firma=request.firma, hash_fisier=h, stare='importat').first()
    if deja:
        messages.warning(
            request,
            f'Acest fișier a fost deja importat pe {deja.creat_la:%d.%m.%Y} ({deja.nr_noi} tranzacții noi).',
        )
        return redirect('banca:acasa')
    try:
        citire.citeste(continut, f.name)
    except citire.EroareFisier as exc:
        messages.error(request, str(exc))
        return redirect('banca:acasa')
    imp = ImportExtras(firma=request.firma, nume_original=f.name[:255], hash_fisier=h, importat_de=request.user)
    imp.fisier.save(f.name, ContentFile(continut), save=False)
    imp.save()
    return redirect('banca:mapare', pk=imp.pk)


@firma_necesara
def mapare(request, pk):
    imp = get_object_or_404(ImportExtras, pk=pk, firma=request.firma)
    if imp.stare == 'importat':
        return redirect('banca:importuri')
    try:
        with imp.fisier.open('rb') as fh:
            tabel = citire.citeste(fh.read(), imp.nume_original)
    except (citire.EroareFisier, FileNotFoundError) as exc:
        messages.error(request, f'Fișierul nu mai poate fi citit: {exc}')
        return redirect('banca:acasa')

    qd = payload_querydict(request) if request.method == 'POST' else None
    conturi = list(_conturi(request))
    iban_gasit = tabel.iban_gasite[0] if tabel.iban_gasite else ''
    cont_sugerat = next((c for c in conturi if c.iban in tabel.iban_gasite), None)
    if request.method == 'POST':
        sel = {k: int(qd[f'col_{k}']) for k, _, _ in mp.CAMPURI if str(qd.get(f'col_{k}', '')).isdigit()}
    else:
        sel = dict(cont_sugerat.profil_import) if cont_sugerat and cont_sugerat.profil_import else mp.ghiceste(tabel.antet)
        sel = {k: v for k, v in sel.items() if isinstance(v, int) and v < len(tabel.antet)}

    din_fisier = importer.conturi_din_fisier(tabel, sel)
    if request.method == 'POST':
        cont_id = qd.get('cont', '')
    elif din_fisier:
        cont_id = 'auto'
    else:
        cont_id = str(cont_sugerat.pk) if cont_sugerat else ''

    conturi_existente = {c.iban for c in conturi}

    def build_props(extra=None):
        props = {
            'imp': {'id': imp.pk, 'nume_original': imp.nume_original},
            'tabel': {
                'format': tabel.format.upper(),
                'nr_randuri': len(tabel.randuri),
                'antet': [str(a) for a in tabel.antet],
            },
            'preview': [[str(c) for c in r] for r in tabel.randuri[:6]],
            'conturi': [
                {'id': str(c.pk), 'label': f'{c.get_banca_display()} · {c.iban} · {c.moneda}'}
                for c in conturi
            ],
            'iban_gasit': iban_gasit,
            'cont_id': cont_id,
            'banci': [[k, v] for k, v in ContBancar.BANCI],
            'campuri': [
                {
                    'cheie': k,
                    'eticheta': e,
                    'obligatoriu': o,
                    'ales': str(sel[k]) if k in sel else '',
                }
                for k, e, o in mp.CAMPURI
            ],
            'coloane': [{'idx': str(i), 'nume': str(nume)} for i, nume in enumerate(tabel.antet)],
            'din_fisier': [
                {'iban': iban, 'n': n, 'existent': iban in conturi_existente}
                for iban, n in din_fisier
            ],
            'nou': {
                k: qd.get(f'nou_{k}', d) if qd is not None else d
                for k, d in (('banca', 'alta'), ('iban', iban_gasit), ('moneda', 'RON'), ('denumire', ''))
            },
            'normalizate': None,
            'nr_valide': 0,
            'nr_sarite': 0,
        }
        if extra:
            props.update(extra)
        return props

    if request.method != 'POST':
        return inertia_render(request, 'Banca/Mapare', build_props())

    eroare = mp.valideaza_mapare(sel)
    cont = None
    if cont_id == 'auto':
        if not din_fisier:
            eroare = eroare or 'Fișierul nu indică IBAN-ul contului: alege contul manual.'
    elif cont_id == 'nou':
        iban = ''.join(qd.get('nou_iban', '').split()).upper()
        if len(iban) < 15:
            eroare = eroare or 'Introdu IBAN-ul contului nou.'
        else:
            cont, _ = ContBancar.objects.get_or_create(
                firma=request.firma,
                iban=iban,
                defaults={
                    'banca': qd.get('nou_banca', 'alta'),
                    'moneda': qd.get('nou_moneda', 'RON') or 'RON',
                    'denumire': qd.get('nou_denumire', '')[:100],
                },
            )
    elif cont_id.isdigit():
        cont = next((c for c in conturi if c.pk == int(cont_id)), None)
    if cont is None and cont_id != 'auto' and not eroare:
        eroare = 'Alege contul bancar (sau creează unul nou).'
    if eroare:
        messages.error(request, eroare)
        return inertia_render(request, 'Banca/Mapare', build_props())

    if qd.get('actiune') == 'previzualizeaza':
        randuri, sarite = importer.normalizeaza_randuri(tabel, sel, cont.moneda if cont else 'RON')
        return inertia_render(
            request,
            'Banca/Mapare',
            build_props({
                'normalizate': [
                    {
                        'data': t['data'].isoformat(),
                        'descriere': t['descriere'],
                        'contrapartida': t['contrapartida'],
                        'suma': str(t['suma']),
                        'moneda': t['moneda'],
                        'sold': str(t['sold']) if t.get('sold') is not None else None,
                    }
                    for t in randuri[:12]
                ],
                'nr_valide': len(randuri),
                'nr_sarite': sarite,
            }),
        )

    try:
        rez = importer.importa(imp, tabel, sel, cont, request.user, firma=request.firma)
    except ValueError as exc:
        messages.error(request, str(exc))
        return inertia_render(request, 'Banca/Mapare', build_props())
    clas = clasificare.clasifica(request.firma)
    propuse = potrivire.propune(TranzactieBancara.objects.filter(import_extras=imp, stare='nepotrivita'))
    conturi_txt = ', '.join(f'{i[-4:]}: {n}' for i, n in rez['conturi'])
    messages.success(
        request,
        f"Import încheiat: {rez['noi']} tranzacții noi ({conturi_txt}), {rez['duplicate']} duplicate ignorate, "
        f"{rez['sarite']} rânduri sărite. Clasificate automat: {clas['proprii']} transferuri proprii, "
        f"{clas['comisioane']} comisioane, {clas['reguli']} după reguli. Propuneri de potrivire: {propuse}.",
    )
    return redirect('banca:tranzactii')


@firma_necesara
def importuri(request):
    return inertia_render(request, 'Banca/Importuri', {
        'importuri': [
            {
                'id': i.pk,
                'nume_original': i.nume_original,
                'creat_la': i.creat_la.isoformat(),
                'cont_banca': i.cont.get_banca_display() if i.cont else None,
                'cont_iban': i.cont.iban if i.cont else None,
                'data_start': i.data_start.isoformat() if i.data_start else None,
                'data_end': i.data_end.isoformat() if i.data_end else None,
                'nr_noi': i.nr_noi,
                'nr_duplicate': i.nr_duplicate,
                'nr_sarite': i.nr_sarite,
                'stare': i.stare,
                'stare_display': i.get_stare_display(),
            }
            for i in ImportExtras.objects.filter(firma=request.firma).select_related('cont')
        ],
    })


@firma_necesara
@require_POST
def import_anuleaza(request, pk):
    """Șterge un import și tranzacțiile lui (potrivirile confirmate se desfac întâi)."""
    imp = get_object_or_404(ImportExtras, pk=pk, firma=request.firma)
    for t in imp.tranzactii.filter(stare='potrivita'):
        potrivire.anuleaza(t)
    imp.tranzactii.all().delete()
    imp.fisier.delete(save=False)
    imp.delete()
    messages.success(request, 'Importul și tranzacțiile lui au fost șterse.')
    return redirect('banca:importuri')


@firma_necesara
def export_csv(request):
    """Registrul filtrat, exportat CSV (pentru contabil)."""
    import csv

    qs, _ = _filtreaza(request)
    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = 'attachment; filename="tranzactii_bancare.csv"'
    resp.write('\ufeff')
    w = csv.writer(resp, delimiter=';')
    w.writerow(['Data', 'Data efectuarii', 'Banca', 'IBAN', 'Moneda', 'Suma', 'Descriere', 'Contraparte', 'IBAN contraparte', 'Referinta', 'Stare'])
    for t in qs.order_by('data', 'id'):
        w.writerow([
            t.data.isoformat(),
            t.data_efectuarii.isoformat() if t.data_efectuarii else '',
            t.cont.get_banca_display(),
            t.cont.iban,
            t.moneda,
            t.suma,
            t.descriere,
            t.contrapartida,
            t.iban_contrapartida,
            t.referinta,
            t.get_stare_display(),
        ])
    return resp


@firma_necesara
def reguli(request):
    from .forms import RegulaForm

    form = RegulaForm(payload_querydict(request) if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        r = form.save(commit=False)
        r.firma = request.firma
        r.save()
        messages.success(request, 'Regulă adăugată. Apasă „Aplică regulile" ca să clasifici tranzacțiile existente.')
        return redirect('banca:reguli')

    body = payload_dict(request) if request.method == 'POST' else {}
    return inertia_render(request, 'Banca/Reguli', {
        'reguli': [
            {
                'id': r.pk,
                'camp_display': r.get_camp_display(),
                'contine': r.contine,
                'actiune_display': r.get_actiune_display(),
                'nota': r.nota,
            }
            for r in RegulaBanca.objects.filter(firma=request.firma)
        ],
        'initial': {
            'camp': str(body.get('camp', 'descriere')),
            'contine': str(body.get('contine', '')),
            'actiune': str(body.get('actiune', 'fara_document')),
            'nota': str(body.get('nota', '')),
        },
        'errors': form_errors(form) if request.method == 'POST' else {},
        'choices': {
            'campuri': [[k, v] for k, v in RegulaBanca.CAMPURI],
            'actiuni': [[k, v] for k, v in RegulaBanca.ACTIUNI],
        },
    })


@firma_necesara
@require_POST
def sterge_regula(request, pk):
    get_object_or_404(RegulaBanca, pk=pk, firma=request.firma).delete()
    return redirect('banca:reguli')


@firma_necesara
@require_POST
def aplica_reguli(request):
    r = clasificare.clasifica(request.firma)
    messages.success(
        request,
        f"Clasificate: {r['proprii']} transferuri între conturile proprii, "
        f"{r['comisioane']} comisioane/dobânzi, {r['reguli']} după regulile tale.",
    )
    return redirect(payload_dict(request).get('next') or 'banca:tranzactii')


@firma_necesara
@require_POST
def incarca_document(request, pk):
    """Încarcă un document (bon, factură externă) pentru o tranzacție și îl alocă pe loc."""
    from apps.dosar.services import documente as sd

    t = get_object_or_404(TranzactieBancara, pk=pk, firma=request.firma)
    f = request.FILES.get('fisier')
    if not f:
        messages.error(request, 'Alege un fișier (PDF, poză sau XML).')
        return redirect('banca:tranzactie', pk=pk)
    liber = alocare.nealocat(t)
    if liber <= alocare.TOL:
        messages.error(request, 'Tranzacția este deja alocată integral.')
        return redirect('banca:tranzactie', pk=pk)
    try:
        doc = sd.creeaza(
            request.firma,
            f.name,
            f.read(),
            request.user,
            directie='emis' if t.suma > 0 else 'primit',
            sursa='tranzactie',
            cauta_partener=False,
            predefinite={'suma': liber, 'partener': t.contrapartida, 'data': t.data, 'moneda': t.moneda},
        )
    except sd.EroareDocument as exc:
        messages.error(request, str(exc))
        return redirect('banca:tranzactie', pk=pk)
    suma_doc = abs(doc.suma) if doc.suma is not None else liber
    de_alocat = min(suma_doc, liber)
    try:
        alocare.aloca(t, [('contabil', doc.pk, de_alocat)], motiv='document încărcat din plată')
    except ValueError as exc:
        messages.error(request, f'Documentul a fost salvat, dar nu s-a putut aloca: {exc}')
        return redirect('dosar:document', pk=doc.pk)
    if doc.suma is not None and abs(abs(doc.suma) - liber) > alocare.TOL:
        messages.warning(
            request,
            f'Documentul are {abs(doc.suma):.2f}, plata avea {liber:.2f} nealocați: alocat {de_alocat:.2f}. Verifică documentul.',
        )
    else:
        messages.success(request, 'Document încărcat și alocat plății.')
    return redirect('banca:tranzactie', pk=pk)


# ── Extrase PDF (pentru dosarul lunar) ───────────────────────────────────

def _luna_param(text):
    try:
        a, m = (text or '').split('-')
        return dt.date(int(a), int(m), 1)
    except (ValueError, TypeError):
        return None


@firma_necesara
def extrase_pdf(request):
    from .models import ExtrasPDF
    from .services import extras_pdf as ep

    if request.method == 'POST':
        cont = _conturi(request).filter(pk=request.POST.get('cont') or 0).first()
        luna = _luna_param(request.POST.get('luna'))
        fisiere = request.FILES.getlist('fisiere')
        if not fisiere:
            messages.error(request, 'Alege cel puțin un fișier PDF.')
        ok = 0
        for f in fisiere:
            try:
                e = ep.salveaza(request.firma, f.name, f.read(), cont, luna, request.user)
                ok += 1
                if e.verificare == 'neconcordant':
                    messages.warning(request, f'{f.name}: {e.mesaj}')
            except ep.EroareExtras as exc:
                messages.error(request, str(exc))
        if ok:
            messages.success(request, f'{ok} extras(e) PDF încărcate.')
        return redirect('banca:extrase_pdf')

    azi = dt.date.today().replace(day=1)
    luni = []
    for i in range(6):
        m = azi.month - i
        a = azi.year
        while m < 1:
            m += 12
            a -= 1
        luni.append(dt.date(a, m, 1))
    pdfuri = {(e.cont_id, e.luna): e for e in ExtrasPDF.objects.filter(firma=request.firma, luna__in=luni).select_related('cont')}
    randuri = []
    for luna in luni:
        celule = []
        for c in ep.conturi_cu_tranzactii(request.firma, luna):
            e = pdfuri.get((c.pk, luna))
            if e and e.verificare != 'ok':
                e.verificare, e.mesaj = ep.verifica(c, luna, e.sold_final)
                e.save(update_fields=['verificare', 'mesaj'])
            celule.append({
                'cont_banca': c.get_banca_display(),
                'iban_scurt': c.iban_scurt,
                'moneda': c.moneda,
                'nr': ep.tranzactii_decontate(c, luna).count(),
                'pdf': (
                    {
                        'id': e.pk,
                        'nume_original': e.nume_original,
                        'verificare': e.verificare,
                        'verificare_display': e.get_verificare_display(),
                        'mesaj': e.mesaj,
                    }
                    if e
                    else None
                ),
            })
        if celule:
            randuri.append({'luna_label': date_format(luna, 'F Y'), 'celule': celule})

    return inertia_render(request, 'Banca/ExtrasePdf', {
        'randuri': randuri,
        'conturi': [
            {'id': str(c.pk), 'label': f'{c.get_banca_display()} · {c.iban_scurt} ({c.moneda})'}
            for c in _conturi(request)
        ],
    })


@firma_necesara
def extras_pdf_fisier(request, pk):
    from django.http import FileResponse
    from .models import ExtrasPDF

    e = get_object_or_404(ExtrasPDF, pk=pk, firma=request.firma)
    return FileResponse(e.fisier.open('rb'), content_type='application/pdf', filename=e.nume_original)


@firma_necesara
@require_POST
def extras_pdf_sterge(request, pk):
    from .models import ExtrasPDF

    e = get_object_or_404(ExtrasPDF, pk=pk, firma=request.firma)
    e.fisier.delete(save=False)
    e.delete()
    messages.success(request, 'Extras PDF șters.')
    return redirect('banca:extrase_pdf')
