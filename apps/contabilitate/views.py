import calendar
import csv
import datetime as dt
import io
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import payload_dict

from .models import (
    ContContabil,
    NotaContabila,
    SoldInitial,
)
from .seed_plan import asigura_plan_general
from .services import balanta as sv_bal
from .services import generare as sv_gen
from .services import inchidere as sv_inc


def _parse_an_luna(request) -> tuple[int, int]:
    azi = dt.date.today()
    luna_param = request.GET.get('luna') or request.POST.get('luna_an')
    if luna_param and '-' in str(luna_param):
        try:
            an_s, l_s = str(luna_param).split('-', 1)
            an, luna = int(an_s), int(l_s)
            if 2000 <= an <= 2100 and 1 <= luna <= 12:
                return an, luna
        except ValueError:
            pass
    try:
        an = int(request.GET.get('an') or azi.year)
        luna = int(request.GET.get('luna') or azi.month)
        if 2000 <= an <= 2100 and 1 <= luna <= 12:
            return an, luna
    except ValueError:
        pass
    return azi.year, azi.month


def _body_an_luna(body: dict) -> tuple[int, int]:
    azi = dt.date.today()
    if body.get('luna_an') and '-' in str(body['luna_an']):
        try:
            a, l = str(body['luna_an']).split('-', 1)
            an, luna = int(a), int(l)
            if 2000 <= an <= 2100 and 1 <= luna <= 12:
                return an, luna
        except ValueError:
            pass
    try:
        an = int(body.get('an') or azi.year)
        luna = int(body.get('luna') or azi.month)
        if 2000 <= an <= 2100 and 1 <= luna <= 12:
            return an, luna
    except (TypeError, ValueError):
        pass
    return azi.year, azi.month


def _dec(val, default='0') -> Decimal:
    try:
        return Decimal(str(val or default).replace(',', '.').strip())
    except InvalidOperation:
        return Decimal(default)


# ── Plan de conturi ────────────────────────────────────────────────────────

@firma_necesara
def plan_conturi(request):
    asigura_plan_general()
    q = request.GET.get('q', '').strip()
    clasa_raw = request.GET.get('clasa', '').strip()
    qs = ContContabil.pentru_firma(request.firma).select_related('parinte')
    if q:
        qs = qs.filter(Q(cod__icontains=q) | Q(denumire__icontains=q))
    if clasa_raw.isdigit():
        qs = qs.filter(clasa=int(clasa_raw))

    conturi = list(qs)
    parinti = [
        {'id': c.pk, 'cod': c.cod, 'denumire': c.denumire, 'tip': c.tip}
        for c in ContContabil.objects.filter(firma__isnull=True, activ=True).order_by('cod')
    ]

    return inertia_render(request, 'Contabilitate/PlanConturi', {
        'conturi': [
            {
                'id': c.pk,
                'cod': c.cod,
                'denumire': c.denumire,
                'clasa': c.clasa,
                'tip': c.tip,
                'tip_display': c.get_tip_display(),
                'este_comun': c.este_comun,
                'este_sistem': c.este_sistem,
                'parinte_cod': c.parinte.cod if c.parinte else None,
            }
            for c in conturi
        ],
        'parinti': parinti,
        'clase': [[str(k), v] for k, v in ContContabil.CLASE],
        'tipuri': [[k, v] for k, v in ContContabil.TIPURI],
        'q': q,
        'clasa': clasa_raw,
        'stat': {
            'total': ContContabil.pentru_firma(request.firma).count(),
            'comune': ContContabil.objects.filter(firma__isnull=True, activ=True).count(),
            'analitice': ContContabil.objects.filter(firma=request.firma, activ=True).count(),
        },
    })


@firma_necesara
@require_POST
def analitic_nou(request):
    body = payload_dict(request)
    cod = str(body.get('cod') or '').strip().upper()
    denumire = str(body.get('denumire') or '').strip()
    parinte_id = body.get('parinte_id')
    tip = str(body.get('tip') or '').strip().upper()

    parinte = (
        ContContabil.objects.filter(firma__isnull=True, pk=parinte_id).first()
        if parinte_id
        else None
    )
    if not cod or not denumire:
        messages.error(request, 'Completează simbolul contului și denumirea.')
        return redirect('contabilitate:plan')

    if parinte and '.' not in cod and not cod.startswith(parinte.cod):
        cod = f'{parinte.cod}.{cod}'

    if not cod[0].isdigit() or not (1 <= int(cod[0]) <= 7):
        messages.error(request, 'Simbolul contului trebuie să înceapă cu o cifră între 1 și 7.')
        return redirect('contabilitate:plan')

    clasa = int(cod[0])
    if tip not in ('A', 'P', 'B'):
        tip = parinte.tip if parinte else 'B'

    if ContContabil.objects.filter(
        Q(firma__isnull=True) | Q(firma=request.firma), cod=cod
    ).exists():
        messages.error(request, f'Contul {cod} există deja în plan.')
        return redirect('contabilitate:plan')

    ContContabil.objects.create(
        firma=request.firma,
        cod=cod,
        denumire=denumire[:255],
        clasa=clasa,
        tip=tip,
        parinte=parinte,
        este_sistem=False,
        activ=True,
    )
    messages.success(request, f'Cont analitic {cod} — {denumire} creat.')
    return redirect('contabilitate:plan')


@firma_necesara
@require_POST
def analitic_sterge(request, pk):
    c = get_object_or_404(ContContabil, pk=pk, firma=request.firma)
    if c.solduri_initiale.exists() or c.linii_debit.exists() or c.linii_credit.exists():
        messages.error(request, f'Contul {c.cod} are solduri sau mișcări și nu poate fi șters.')
    else:
        c.delete()
        messages.success(request, f'Contul analitic {c.cod} a fost șters.')
    return redirect('contabilitate:plan')


# ── Solduri inițiale ───────────────────────────────────────────────────────

@firma_necesara
def solduri_initiale(request):
    asigura_plan_general()
    azi = dt.date.today()
    date_existente = list(
        SoldInitial.objects.filter(firma=request.firma)
        .values_list('data', flat=True)
        .distinct()
        .order_by('-data')
    )
    data_param = request.GET.get('data') or ''
    if data_param:
        try:
            data_ref = dt.date.fromisoformat(data_param)
        except ValueError:
            data_ref = date_existente[0] if date_existente else dt.date(azi.year, 1, 1)
    else:
        data_ref = date_existente[0] if date_existente else dt.date(azi.year, 1, 1)

    if request.method == 'POST':
        body = payload_dict(request)
        try:
            data_post = dt.date.fromisoformat(str(body.get('data') or data_ref.isoformat()))
        except ValueError:
            data_post = data_ref
        randuri = body.get('randuri') or []
        try:
            rez = sv_bal.salveaza_solduri_initiale(
                request.firma,
                data_post,
                [
                    {
                        'cont': r.get('cont_id'),
                        'debit': _dec(r.get('debit')),
                        'credit': _dec(r.get('credit')),
                        'observatii': r.get('observatii', ''),
                    }
                    for r in randuri
                    if isinstance(r, dict)
                ],
                inlocuieste_tot=True,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        else:
            if rez['echilibrat']:
                messages.success(request, f'Solduri inițiale salvate și echilibrate (D = C = {rez["total_debit"]:.2f} RON).')
            else:
                messages.warning(
                    request,
                    f'Solduri salvate, dar există o diferență D − C de {rez["diferenta"]:.2f} RON.',
                )
        return redirect(f'/contabilitate/solduri-initiale/?data={data_post.isoformat()}')

    existente = list(
        SoldInitial.objects.filter(firma=request.firma, data=data_ref)
        .select_related('cont')
        .order_by('cont__cod')
    )
    td = sum((s.debit for s in existente), Decimal('0.00'))
    tc = sum((s.credit for s in existente), Decimal('0.00'))

    conturi = list(ContContabil.pentru_firma(request.firma))
    return inertia_render(request, 'Contabilitate/SolduriInitiale', {
        'dataRef': data_ref.isoformat(),
        'dateExistente': [d.isoformat() for d in date_existente],
        'randuri': [
            {
                'cont_id': s.cont_id,
                'cod': s.cont.cod,
                'denumire': s.cont.denumire,
                'tip': s.cont.tip,
                'debit': str(s.debit),
                'credit': str(s.credit),
                'observatii': s.observatii,
            }
            for s in existente
        ],
        'conturi': [
            {'id': c.pk, 'cod': c.cod, 'denumire': c.denumire, 'tip': c.tip}
            for c in conturi
        ],
        'totalDebit': str(td),
        'totalCredit': str(tc),
        'diferenta': str(td - tc),
        'echilibrat': abs(td - tc) <= Decimal('0.01'),
    })


@firma_necesara
def solduri_model_xlsx(request):
    """Generează model Excel (.xlsx) precompletat cu planul de conturi și soldurile curente la data selectată."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    asigura_plan_general()
    azi = dt.date.today()
    data_str = request.GET.get('data') or ''
    try:
        data_ref = dt.date.fromisoformat(data_str)
    except ValueError:
        data_ref = dt.date(azi.year, 1, 1)

    existente = {
        s.cont_id: s
        for s in SoldInitial.objects.filter(firma=request.firma, data=data_ref)
    }
    conturi = list(ContContabil.pentru_firma(request.firma))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Solduri Initiale'
    ws.freeze_panes = 'A2'

    headers = [
        'Cont',
        'Denumire',
        'Tip',
        'Sold Initial Debitor',
        'Sold Initial Creditor',
        'Observatii',
    ]
    ws.append(headers)
    head_fill = PatternFill(start_color='1E293B', end_color='1E293B', fill_type='solid')
    head_font = Font(bold=True, color='FFFFFF')
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = head_fill
        cell.font = head_font
        cell.alignment = Alignment(horizontal='center' if col_idx in (1, 3, 4, 5) else 'left')

    for c in conturi:
        s = existente.get(c.pk)
        ws.append([
            c.cod,
            c.denumire,
            c.tip,
            float(s.debit) if s else 0.0,
            float(s.credit) if s else 0.0,
            s.observatii if s else '',
        ])
        row_idx = ws.max_row
        ws.cell(row=row_idx, column=4).number_format = '#,##0.00'
        ws.cell(row=row_idx, column=5).number_format = '#,##0.00'

    last_data_row = ws.max_row
    total_row = last_data_row + 1
    ws.append([
        'TOTAL',
        f'Verificare echilibru ({request.firma.cif_tva} · {data_ref.isoformat()})',
        '',
        f'=SUM(D2:D{last_data_row})',
        f'=SUM(E2:E{last_data_row})',
        f'=D{total_row}-E{total_row}',
    ])
    tot_fill = PatternFill(start_color='F1F5F9', end_color='F1F5F9', fill_type='solid')
    tot_font = Font(bold=True)
    for col_idx in range(1, 7):
        cell = ws.cell(row=total_row, column=col_idx)
        cell.fill = tot_fill
        cell.font = tot_font
    ws.cell(row=total_row, column=4).number_format = '#,##0.00'
    ws.cell(row=total_row, column=5).number_format = '#,##0.00'
    ws.cell(row=total_row, column=6).number_format = '#,##0.00'

    widths = {1: 14, 2: 52, 3: 8, 4: 22, 5: 22, 6: 26}
    for col_idx, w in widths.items():
        col_letter = openpyxl.utils.get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = w

    ws_inst = wb.create_sheet('Instructiuni')
    ws_inst.column_dimensions['A'].width = 95
    instructiuni = [
        f'Model preluare solduri initiale — {request.firma.denumire} ({request.firma.cif_tva})',
        f'Data de referinta: {data_ref.isoformat()}',
        '',
        'Cum se utilizeaza:',
        '1. Preluati din balanta PDF valorile finale de la sfarsitul perioadei anterioare si completati-le pe foaia "Solduri Initiale":',
        '   - Coloana D: Sold Initial Debitor',
        '   - Coloana E: Sold Initial Creditor',
        '2. Conturile fara sold pot ramane cu 0.00 (vor fi ignorate automat la import).',
        '3. Daca aveti analitice (ex. 5121.BT sau 4551.POPESCU), adaugati un rand cu simbolul <PARINTE>.<SUFIX> si denumirea dorita.',
        '4. Verificati pe randul TOTAL (ultima linie) ca diferenta D - C din coloana F este 0.00.',
        '5. Salvati fisierul (.xlsx) si incarcati-l direct in aplicatie folosind butonul "Import Excel / CSV".',
        '   (Alternativ, puteti exporta foaia ca CSV cu separator ";" sau "," si sa o importati.)',
    ]
    for idx, text in enumerate(instructiuni, start=1):
        cell = ws_inst.cell(row=idx, column=1, value=text)
        if idx in (1, 4):
            cell.font = Font(bold=True)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = f'attachment; filename="model_solduri_initiale_{request.firma.cif}_{data_ref.isoformat()}.xlsx"'
    return resp


_TIP_IMPLICIT_CLASA = {1: 'P', 2: 'A', 3: 'A', 4: 'B', 5: 'A', 6: 'A', 7: 'P'}


def _creeaza_cont_import(firma, cod: str, den_row: str = '', tip_row: str = ''):
    """Creează automat în planul firmei un cont/analitic valid necunoscut la importul soldurilor."""
    if len(cod) < 3 or not cod[0].isdigit() or not (1 <= int(cod[0]) <= 7):
        return None
    if not all(ch.isalnum() or ch in '.-_/' for ch in cod):
        return None

    baza = None
    if '.' in cod:
        baza = ContContabil.rezolva_cod(firma, cod.split('.', 1)[0])
    if not baza:
        for idx in range(len(cod) - 1, 2, -1):
            baza = ContContabil.rezolva_cod(firma, cod[:idx])
            if baza:
                break

    if den_row:
        den = den_row
    elif baza and '.' in cod:
        den = f'{baza.denumire} ({cod.split(".", 1)[1]})'
    elif baza:
        den = f'{baza.denumire} ({cod})'
    else:
        den = f'Cont {cod}'

    tip = tip_row if tip_row in ('A', 'P', 'B') else (
        baza.tip if baza else _TIP_IMPLICIT_CLASA[int(cod[0])]
    )
    return ContContabil.objects.create(
        firma=firma,
        cod=cod,
        denumire=den[:255],
        clasa=int(cod[0]),
        tip=tip,
        parinte=baza,
        este_sistem=False,
        activ=True,
    )


def _extrage_randuri_tabel(rows_iter, firma):
    """Parsează rânduri din Excel (.xlsx) sau CSV (format model 6 col sau simplificat 3-4 col)."""
    rows = list(rows_iter)
    if not rows:
        return [], []

    # Detectare antet
    first = [str(x or '').strip().lower() for x in rows[0]]
    col_cod, col_den, col_tip, col_deb, col_cred, col_obs = 0, None, None, 1, 2, 3
    start_idx = 0
    if any('cont' in c or 'simbol' in c for c in first) or any('debit' in c for c in first):
        start_idx = 1
        for i, h in enumerate(first):
            if 'denumire' in h or 'nume' in h:
                col_den = i
            elif 'cont' in h or 'simbol' in h:
                col_cod = i
            elif h == 'tip' or h.startswith('tip ') or h.endswith(' tip'):
                col_tip = i
            elif 'debit' in h:
                col_deb = i
            elif 'credit' in h:
                col_cred = i
            elif 'obs' in h:
                col_obs = i
    elif len(first) >= 5 and len(first[2]) <= 3:
        col_cod, col_den, col_tip, col_deb, col_cred, col_obs = 0, 1, 2, 3, 4, 5

    randuri = []
    nepotrivite = []
    for row in rows[start_idx:]:
        if len(row) <= max(col_cod, col_deb, col_cred):
            continue
        raw_cod = row[col_cod]
        if isinstance(raw_cod, float) and raw_cod.is_integer():
            cod = str(int(raw_cod))
        else:
            cod = str(raw_cod or '').strip().upper()
        if not cod or not cod[0].isdigit() or not (1 <= int(cod[0]) <= 7):
            continue

        d = _dec(row[col_deb])
        c = _dec(row[col_cred])
        if d == 0 and c == 0:
            continue

        cont = ContContabil.rezolva_cod(firma, cod)
        if not cont:
            den_row = (
                str(row[col_den] or '').strip()
                if col_den is not None and col_den < len(row)
                else ''
            )
            tip_row = (
                str(row[col_tip] or '').strip().upper()
                if col_tip is not None and col_tip < len(row)
                else ''
            )
            cont = _creeaza_cont_import(firma, cod, den_row, tip_row)
        if not cont:
            nepotrivite.append(cod)
            continue

        obs = str(row[col_obs] or '').strip() if col_obs is not None and col_obs < len(row) else ''
        randuri.append({
            'cont': cont,
            'debit': d,
            'credit': c,
            'observatii': obs,
        })
    return randuri, nepotrivite


@firma_necesara
@require_POST
def solduri_import_csv(request):
    asigura_plan_general()
    data_str = request.POST.get('data') or ''
    try:
        data_ref = dt.date.fromisoformat(data_str)
    except ValueError:
        data_ref = dt.date(dt.date.today().year, 1, 1)

    fisier = request.FILES.get('fisier')
    if not fisier:
        messages.error(request, 'Selectează un fișier Excel (.xlsx) sau CSV.')
        return redirect(f'/contabilitate/solduri-initiale/?data={data_ref.isoformat()}')

    fname = (fisier.name or '').lower()
    if fname.endswith(('.xlsx', '.xlsm')):
        import openpyxl

        try:
            wb = openpyxl.load_workbook(io.BytesIO(fisier.read()), data_only=True, read_only=True)
            ws = wb.active
            rows_iter = ws.iter_rows(values_only=True)
            randuri, nepotrivite = _extrage_randuri_tabel(rows_iter, request.firma)
        except Exception as exc:
            messages.error(request, f'Nu am putut citi fișierul Excel: {exc}')
            return redirect(f'/contabilitate/solduri-initiale/?data={data_ref.isoformat()}')
    else:
        raw = fisier.read().decode('utf-8-sig', errors='replace')
        lines = raw.splitlines()
        delim = ';' if lines and ';' in lines[0] else ','
        rows_iter = csv.reader(io.StringIO(raw), delimiter=delim)
        randuri, nepotrivite = _extrage_randuri_tabel(rows_iter, request.firma)

    if not randuri:
        messages.error(request, 'Nu am găsit conturi cu solduri nenule în fișier (coloane: Cont, Debit, Credit).')
    else:
        rez = sv_bal.salveaza_solduri_initiale(request.firma, data_ref, randuri, inlocuieste_tot=False)
        msg = f'Importate {len(randuri)} conturi (D={rez["total_debit"]:.2f}, C={rez["total_credit"]:.2f}).'
        if nepotrivite:
            msg += f' Conturi necunoscute sărite: {", ".join(nepotrivite[:5])}.'
        messages.success(request, msg)
    return redirect(f'/contabilitate/solduri-initiale/?data={data_ref.isoformat()}')


# ── Note contabile (Registrul Jurnal) ──────────────────────────────────────

@firma_necesara
def note_lista(request):
    asigura_plan_general()
    an, luna = _parse_an_luna(request)
    luna_start = dt.date(an, luna, 1)
    luna_end = dt.date(an, luna, calendar.monthrange(an, luna)[1])
    tip = request.GET.get('tip', '').strip()
    q = request.GET.get('q', '').strip()

    qs = (
        NotaContabila.objects.filter(firma=request.firma, data__range=(luna_start, luna_end))
        .prefetch_related('linii__cont_debit', 'linii__cont_credit')
        .order_by('-data', '-numar', '-id')
    )
    if tip:
        qs = qs.filter(tip=tip)
    if q:
        qs = qs.filter(
            Q(explicatie__icontains=q)
            | Q(nr_document__icontains=q)
            | Q(linii__cont_debit__cod__icontains=q)
            | Q(linii__cont_credit__cod__icontains=q)
        ).distinct()

    note = list(qs)
    rulaj_luna = sum((n.total_suma for n in note), Decimal('0.00'))

    return inertia_render(request, 'Contabilitate/NoteContabile', {
        'an': an,
        'luna': luna,
        'lunaAn': f'{an}-{luna:02d}',
        'inchisa': sv_bal.perioada_este_inchisa(request.firma, luna_start),
        'tip': tip,
        'q': q,
        'tipuri': [[k, v] for k, v in NotaContabila.TIPURI],
        'rulajTotal': str(rulaj_luna),
        'note': [
            {
                'id': n.pk,
                'numar': n.numar,
                'data': n.data.isoformat(),
                'tip': n.tip,
                'tip_display': n.get_tip_display(),
                'nr_document': n.nr_document,
                'explicatie': n.explicatie,
                'total': str(n.total_suma),
                'linii': [
                    {
                        'id': l.pk,
                        'debit_cod': l.cont_debit.cod,
                        'debit_den': l.cont_debit.denumire,
                        'credit_cod': l.cont_credit.cod,
                        'credit_den': l.cont_credit.denumire,
                        'suma': str(l.suma),
                        'explicatie': l.explicatie,
                    }
                    for l in n.linii.all()
                ],
            }
            for n in note
        ],
    })


@firma_necesara
def nota_form(request):
    asigura_plan_general()
    conturi = [
        {'id': str(c.pk), 'cod': c.cod, 'denumire': c.denumire, 'label': f'{c.cod} — {c.denumire}'}
        for c in ContContabil.pentru_firma(request.firma)
    ]

    if request.method == 'POST':
        body = payload_dict(request)
        try:
            data = dt.date.fromisoformat(str(body.get('data') or dt.date.today().isoformat()))
        except ValueError:
            data = dt.date.today()
        explicatie = str(body.get('explicatie') or '').strip()
        nr_document = str(body.get('nr_document') or '').strip()
        linii_raw = body.get('linii') or []

        linii = []
        for l in linii_raw:
            if not isinstance(l, dict):
                continue
            cd = l.get('cont_debit')
            cc = l.get('cont_credit')
            s = _dec(l.get('suma'))
            if not cd and not cc and s == 0:
                continue
            linii.append({
                'cont_debit': int(cd) if str(cd).isdigit() else str(cd),
                'cont_credit': int(cc) if str(cc).isdigit() else str(cc),
                'suma': s,
                'explicatie': l.get('explicatie', ''),
            })
        try:
            nota = sv_bal.creeaza_nota(
                firma=request.firma,
                data=data,
                explicatie=explicatie,
                nr_document=nr_document,
                linii=linii,
                tip='manual',
                user=request.user,
            )
        except ValueError as exc:
            return inertia_render(request, 'Contabilitate/NotaForm', {
                'conturi': conturi,
                'initial': {
                    'data': data.isoformat(),
                    'nr_document': nr_document,
                    'explicatie': explicatie,
                },
                'initialLines': linii_raw,
                'error': str(exc),
            })
        messages.success(request, f'Notă contabilă NC {nota.numar}/{nota.data:%d.%m.%Y} înregistrată.')
        return redirect(f'/contabilitate/note/?luna={data.year}-{data.month:02d}')

    return inertia_render(request, 'Contabilitate/NotaForm', {
        'conturi': conturi,
        'initial': {
            'data': dt.date.today().isoformat(),
            'nr_document': '',
            'explicatie': '',
        },
        'initialLines': [
            {'cont_debit': '', 'cont_credit': '', 'suma': '', 'explicatie': ''},
        ],
        'error': '',
    })


@firma_necesara
@require_POST
def preia_luna_view(request):
    asigura_plan_general()
    body = payload_dict(request)
    an, luna = _body_an_luna(body)
    try:
        rez = sv_gen.preia_note_din_luna(request.firma, an, luna, user=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        if rez['total'] == 0:
            messages.info(request, f'Nu există documente noi necontabilizate în {luna:02d}.{an}.')
        else:
            messages.success(
                request,
                f'Generate {rez["total"]} note contabile (facturi emise: {rez["facturi_emise"]}, '
                f'primite: {rez["facturi_primite"]}, bancă: {rez["banca_potriviri"] + rez["banca_persoane"]}, '
                f'persoane: {rez["obligatii_persoane"]}).',
            )
    return redirect(f'/contabilitate/note/?luna={an}-{luna:02d}')


@firma_necesara
@require_POST
def nota_sterge(request, pk):
    nota = get_object_or_404(NotaContabila, pk=pk, firma=request.firma)
    luna_an = f'{nota.data.year}-{nota.data.month:02d}'
    try:
        sv_bal.verifica_perioada_deschisa(request.firma, nota.data)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        nota.delete()
        messages.success(request, 'Notă contabilă ștearsă.')
    return redirect(f'/contabilitate/note/?luna={luna_an}')


# ── Fișa de cont ───────────────────────────────────────────────────────────

@firma_necesara
def fisa_cont_view(request, cod=''):
    asigura_plan_general()
    conturi = list(ContContabil.pentru_firma(request.firma))
    cod_ales = (cod or request.GET.get('cod') or '5121').strip().upper()
    cont = ContContabil.rezolva_cod(request.firma, cod_ales) or conturi[0]

    azi = dt.date.today()
    luna_start_def = dt.date(azi.year, azi.month, 1)
    luna_end_def = dt.date(azi.year, azi.month, calendar.monthrange(azi.year, azi.month)[1])

    try:
        data_start = dt.date.fromisoformat(request.GET.get('start') or luna_start_def.isoformat())
    except ValueError:
        data_start = luna_start_def
    try:
        data_end = dt.date.fromisoformat(request.GET.get('end') or luna_end_def.isoformat())
    except ValueError:
        data_end = luna_end_def

    rez = sv_bal.fisa_cont(request.firma, cont, data_start, data_end)
    return inertia_render(request, 'Contabilitate/FisaCont', {
        'cont': {
            'id': cont.pk,
            'cod': cont.cod,
            'denumire': cont.denumire,
            'tip': cont.tip,
            'tip_display': cont.get_tip_display(),
        },
        'conturi': [
            {'cod': c.cod, 'label': f'{c.cod} — {c.denumire}'}
            for c in conturi
        ],
        'dataStart': data_start.isoformat(),
        'dataEnd': data_end.isoformat(),
        'soldInitial': str(rez['sold_initial_net']),
        'rulajDebit': str(rez['rulaj_debit']),
        'rulajCredit': str(rez['rulaj_credit']),
        'soldFinal': str(rez['sold_final_net']),
        'miscari': [
            {
                'id': m['id'],
                'nota_id': m['nota_id'],
                'numar': m['numar'],
                'data': m['data'].isoformat(),
                'nr_document': m['nr_document'],
                'explicatie': m['explicatie'],
                'corespondent_cod': m['corespondent_cod'],
                'corespondent_denumire': m['corespondent_denumire'],
                'debit': str(m['debit']),
                'credit': str(m['credit']),
                'sold': str(m['sold']),
            }
            for m in rez['miscari']
        ],
    })


# ── Închidere de lună & calcule fiscale ────────────────────────────────────

@firma_necesara
def inchidere_luna(request):
    asigura_plan_general()
    an, luna = _parse_an_luna(request)
    prev = sv_inc.preview_inchidere(request.firma, an, luna)

    return inertia_render(request, 'Contabilitate/InchidereLuna', {
        'an': an,
        'luna': luna,
        'lunaAn': f'{an}-{luna:02d}',
        'inchisa': prev['inchisa'],
        'notaTvaId': prev['nota_tva_id'],
        'notaRezultatId': prev['nota_rezultat_id'],
        'platitorTva': prev['platitor_tva'],
        'tva': {
            'colectata': str(prev['tva']['colectata']),
            'deductibila': str(prev['tva']['deductibila']),
            'diferenta': str(prev['tva']['diferenta']),
            'tip': prev['tva']['tip'],
        },
        'inchidere121': {
            'necesara': prev['inchidere_121']['necesara'],
            'total_venituri': str(prev['inchidere_121']['total_venituri']),
            'total_cheltuieli': str(prev['inchidere_121']['total_cheltuieli']),
            'venituri': [
                {'cod': v['cod'], 'denumire': v['denumire'], 'suma': str(v['suma']), 'debit': v['debit'], 'credit': v['credit']}
                for v in prev['inchidere_121']['venituri']
            ],
            'cheltuieli': [
                {'cod': c['cod'], 'denumire': c['denumire'], 'suma': str(c['suma']), 'debit': c['debit'], 'credit': c['credit']}
                for c in prev['inchidere_121']['cheltuieli']
            ],
        },
        'fiscal': {
            'venituri_luna': str(prev['fiscal']['venituri_luna']),
            'cheltuieli_luna': str(prev['fiscal']['cheltuieli_luna']),
            'rezultat_brut': str(prev['fiscal']['rezultat_brut']),
            'micro_1': str(prev['fiscal']['micro_1']),
            'micro_3': str(prev['fiscal']['micro_3']),
            'profit_16': str(prev['fiscal']['profit_16']),
        },
    })


@firma_necesara
@require_POST
def inchidere_tva_view(request):
    asigura_plan_general()
    an, luna = _body_an_luna(payload_dict(request))
    try:
        nota = sv_inc.executa_inchidere_tva(request.firma, an, luna, user=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'Regularizarea TVA a fost generată (NC {nota.numar}).')
    return redirect(f'/contabilitate/inchidere/?luna={an}-{luna:02d}')


@firma_necesara
@require_POST
def inchidere_rezultat_view(request):
    asigura_plan_general()
    an, luna = _body_an_luna(payload_dict(request))
    try:
        nota = sv_inc.executa_inchidere_rezultat(request.firma, an, luna, user=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'Conturile de venituri și cheltuieli au fost închise în 121 (NC {nota.numar}).')
    return redirect(f'/contabilitate/inchidere/?luna={an}-{luna:02d}')


@firma_necesara
@require_POST
def inchidere_impozit_view(request):
    asigura_plan_general()
    body = payload_dict(request)
    an, luna = _body_an_luna(body)
    regim = str(body.get('regim') or 'micro')
    suma = _dec(body.get('suma'))
    try:
        nota = sv_inc.inregistreaza_impozit(request.firma, an, luna, regim, suma, user=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'Nota de impozit ({nota.explicatie}) a fost înregistrată.')
    return redirect(f'/contabilitate/inchidere/?luna={an}-{luna:02d}')


@firma_necesara
@require_POST
def inchidere_stare_view(request):
    body = payload_dict(request)
    an, luna = _body_an_luna(body)
    inchisa = bool(body.get('inchisa') in (True, 'true', '1', 'on'))
    sv_inc.seteaza_stare_perioada(request.firma, an, luna, inchisa, user=request.user)
    messages.success(request, f'Perioada {luna:02d}.{an} a fost {"închisă" if inchisa else "redeschisă"}.')
    return redirect(f'/contabilitate/inchidere/?luna={an}-{luna:02d}')


# ── Balanță de verificare ──────────────────────────────────────────────────

@firma_necesara
def balanta_view(request):
    asigura_plan_general()
    an, luna = _parse_an_luna(request)
    toate = request.GET.get('toate') == '1'
    bal = sv_bal.calculeaza_balanta(request.firma, an, luna, ascunde_zero=not toate)

    return inertia_render(request, 'Contabilitate/Balanta', {
        'an': an,
        'luna': luna,
        'lunaAn': f'{an}-{luna:02d}',
        'dataSi': bal['data_si'].isoformat() if bal['data_si'] else None,
        'toate': toate,
        'echilibrat': bal['echilibrat'],
        'inchisa': sv_bal.perioada_este_inchisa(request.firma, dt.date(an, luna, 1)),
        'randuri': [
            {
                'id': r['id'],
                'cod': r['cod'],
                'denumire': r['denumire'],
                'clasa': r['clasa'],
                'tip': r['tip'],
                'si_d': str(r['si_d']), 'si_c': str(r['si_c']),
                'prec_d': str(r['prec_d']), 'prec_c': str(r['prec_c']),
                'cur_d': str(r['cur_d']), 'cur_c': str(r['cur_c']),
                'tot_d': str(r['tot_d']), 'tot_c': str(r['tot_c']),
                'sf_d': str(r['sf_d']), 'sf_c': str(r['sf_c']),
            }
            for r in bal['randuri']
        ],
        'totaluri': {k: str(v) for k, v in bal['totaluri'].items()},
    })


@firma_necesara
def balanta_export_csv(request):
    asigura_plan_general()
    an, luna = _parse_an_luna(request)
    toate = request.GET.get('toate') == '1'
    bal = sv_bal.calculeaza_balanta(request.firma, an, luna, ascunde_zero=not toate)

    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="balanta_{request.firma.cif}_{an}_{luna:02d}.csv"'
    resp.write('\ufeff')
    w = csv.writer(resp, delimiter=';')
    w.writerow([
        'Cont', 'Denumire', 'Tip',
        'SI Debit', 'SI Credit',
        'Rulaj Prec Debit', 'Rulaj Prec Credit',
        'Rulaj Curent Debit', 'Rulaj Curent Credit',
        'Total Sume Debit', 'Total Sume Credit',
        'Sold Final Debit', 'Sold Final Credit',
    ])
    for r in bal['randuri']:
        w.writerow([
            r['cod'], r['denumire'], r['tip'],
            r['si_d'], r['si_c'],
            r['prec_d'], r['prec_c'],
            r['cur_d'], r['cur_c'],
            r['tot_d'], r['tot_c'],
            r['sf_d'], r['sf_c'],
        ])
    t = bal['totaluri']
    w.writerow([
        'TOTAL', '', '',
        t['si_d'], t['si_c'],
        t['prec_d'], t['prec_c'],
        t['cur_d'], t['cur_c'],
        t['tot_d'], t['tot_c'],
        t['sf_d'], t['sf_c'],
    ])
    return resp
