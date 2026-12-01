"""Documente din SPV: facturi primite de la furnizori + facturi trimise (arhivă locală)."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from inertia import render as inertia_render

from apps.firme.decorators import firma_necesara
from apps.firme.inertia_utils import page_meta, payload_dict

from .models import DocumentSPV
from .services import spv_sync, ubl_parser

LIMITA_DESCARCARE = 30     # per apăsare de buton, ca să încapă în timeout-ul cererii


@firma_necesara
def documente(request):
    qs = DocumentSPV.objects.filter(firma=request.firma)
    dir_ = request.GET.get('dir', 'primite')
    if dir_ == 'de_platit':
        qs = qs.filter(tip__icontains='PRIMITA', platita_la__isnull=True, stare='parsat').order_by('data_scadenta', 'id')
    elif dir_ == 'trimise':
        qs = qs.filter(tip__icontains='TRIMISA')
    elif dir_ == 'erori':
        qs = qs.filter(Q(tip__icontains='ERORI') | Q(tip__icontains='MESAJ'))
    else:
        dir_ = 'primite'
        qs = qs.filter(tip__icontains='PRIMITA')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(furnizor_nume__icontains=q)
            | Q(beneficiar_nume__icontains=q)
            | Q(numar_factura__icontains=q)
            | Q(furnizor_cif__icontains=q)
            | Q(cif_emitent__icontains=q)
        )
    stat = DocumentSPV.objects.filter(firma=request.firma).aggregate(
        nedescarcate=Count('id', filter=Q(stare='nou')),
        erori=Count('id', filter=Q(stare='eroare')),
        de_platit=Count('id', filter=Q(tip__icontains='PRIMITA', platita_la__isnull=True, stare='parsat')),
    )
    pagina = Paginator(qs, 50).get_page(request.GET.get('p'))
    return inertia_render(request, 'Efactura/Documente', {
        'items': [
            {
                'id': d.pk,
                'data': d.data_emitere.isoformat() if d.data_emitere else (d.data_creare.isoformat() if d.data_creare else None),
                'partener': (
                    d.beneficiar_nume or d.cif_beneficiar
                    if dir_ == 'trimise'
                    else d.furnizor_nume or d.cif_emitent
                ),
                'numar_factura': d.numar_factura,
                'valoare_totala': str(d.valoare_totala) if d.valoare_totala is not None else None,
                'moneda': d.moneda,
                'stare': d.stare,
                'stare_display': d.get_stare_display(),
                'data_scadenta': d.data_scadenta.isoformat() if d.data_scadenta else None,
                'stare_plata': list(d.stare_plata) if d.stare == 'parsat' else None,
                'iban_furnizor': d.iban_furnizor,
            }
            for d in pagina
        ],
        'pagination': page_meta(pagina),
        'dir': dir_,
        'q': q,
        'stat': stat,
    })


@firma_necesara
@require_POST
def sincronizeaza(request):
    """Lista nouă de la ANAF + descărcarea (în loturi) a documentelor nedescărcate."""
    lista_flag = str(payload_dict(request).get('lista', '1'))
    if lista_flag == '1':
        r = spv_sync.sincronizeaza(request.firma)
        if not r['ok']:
            messages.error(request, f"Sincronizare eșuată: {r['error']}")
            return redirect('efactura:documente')
        messages.info(request, f"Lista ANAF (ultimele 60 de zile): {r['noi']} documente noi.")
    d = spv_sync.descarca_urmatoarele(request.firma, limit=LIMITA_DESCARCARE)
    if d['error']:
        messages.error(request, d['error'])
    else:
        msg = f"Descărcate: {d['ok']}" + (f", cu erori: {d['esec']}" if d['esec'] else '')
        if d['ramase']:
            messages.warning(
                request,
                f"{msg}. Mai sunt {d['ramase']} de descărcat — apasă din nou „Descarcă următoarele\".",
            )
        else:
            messages.success(request, f'{msg}. Toate documentele sunt descărcate.')
    return redirect('efactura:documente')


def _doc(request, pk):
    return get_object_or_404(DocumentSPV, pk=pk, firma=request.firma)


@firma_necesara
def document_detaliu(request, pk):
    doc = _doc(request, pk)
    detalii = None
    if doc.zip_arhiva and doc.e_factura:
        try:
            xml = ubl_parser.extrage_xml_din_zip(doc.zip_arhiva.open('rb').read())
            detalii = ubl_parser.detalii_factura(xml) if xml else None
        except Exception:
            detalii = None

    det_data = None
    if detalii:
        p = detalii['plata']
        det_data = {
            'de_plata': str(detalii['de_plata']),
            'moneda': detalii['moneda'],
            'furnizor_nume': detalii['furnizor_nume'],
            'furnizor_cif': detalii['furnizor_cif'],
            'furnizor_adresa': detalii['furnizor_adresa'],
            'beneficiar_nume': detalii['beneficiar_nume'],
            'beneficiar_cif': detalii['beneficiar_cif'],
            'beneficiar_adresa': detalii['beneficiar_adresa'],
            'data_emitere': detalii['data_emitere'].isoformat() if detalii.get('data_emitere') else None,
            'valoare_fara_tva': str(detalii['valoare_fara_tva']),
            'valoare_tva': str(detalii['valoare_tva']),
            'note': detalii.get('note') or [],
            'linii': [
                {
                    'denumire': l['denumire'],
                    'cantitate': str(l['cantitate']),
                    'um': l['um'],
                    'pret_unitar': str(l['pret_unitar']),
                    'cota_tva': str(l['cota_tva']) if l['cota_tva'] is not None else '',
                    'valoare': str(l['valoare']),
                }
                for l in detalii.get('linii') or []
            ],
            'plata': {
                'scadenta': p['scadenta'].isoformat() if p.get('scadenta') else None,
                'titular': p.get('titular') or '',
                'termeni': p.get('termeni') or [],
                'nota': p.get('nota') or [],
                'conturi': [
                    {
                        'mod': c.get('mod') or '',
                        'cod': c.get('cod') or '',
                        'iban': c.get('iban') or '',
                        'bic': c.get('bic') or '',
                        'banca': c.get('banca') or '',
                        'referinta': c.get('referinta') or '',
                    }
                    for c in p.get('conturi') or []
                ],
            },
        }

    potriviri = [
        {
            'tranzactie_id': pl.tranzactie.pk,
            'data': pl.tranzactie.data.isoformat(),
            'banca': pl.tranzactie.cont.get_banca_display(),
            'suma': str(pl.suma),
        }
        for pl in doc.potriviri.filter(confirmata=True).select_related('tranzactie', 'tranzactie__cont')
    ]

    return inertia_render(request, 'Efactura/DocumentDetaliu', {
        'd': {
            'id': doc.pk,
            'tip': doc.tip,
            'numar_factura': doc.numar_factura,
            'id_anaf': doc.id_anaf,
            'id_solicitare': doc.id_solicitare,
            'data_creare': doc.data_creare.isoformat() if doc.data_creare else None,
            'primita': doc.primita,
            'has_zip': bool(doc.zip_arhiva),
            'stare': doc.stare,
            'stare_display': doc.get_stare_display(),
            'stare_plata': list(doc.stare_plata),
            'platita_la': doc.platita_la.isoformat() if doc.platita_la else None,
            'platit': str(doc.platit),
            'restant': str(doc.restant),
            'eroare': doc.eroare,
            'detalii': doc.detalii,
        },
        'det': det_data,
        'potriviri': potriviri,
    })


@firma_necesara
@require_POST
def document_plata(request, pk):
    """Marchează documentul ca plătit (data din formular sau azi) sau anulează marcarea."""
    import datetime as dt

    doc = _doc(request, pk)
    body = payload_dict(request)
    if body.get('anuleaza'):
        doc.platita_la = None
    else:
        try:
            doc.platita_la = dt.date.fromisoformat(str(body.get('data', '')))
        except ValueError:
            doc.platita_la = dt.date.today()
    doc.save(update_fields=['platita_la', 'actualizat_la'])
    return redirect('efactura:document_detaliu', pk=pk)


@firma_necesara
def document_zip(request, pk):
    doc = _doc(request, pk)
    if not doc.zip_arhiva:
        raise Http404('Documentul nu e descărcat.')
    return FileResponse(doc.zip_arhiva.open('rb'), as_attachment=True, filename=f'{doc.id_anaf}.zip')


@firma_necesara
def document_xml(request, pk):
    doc = _doc(request, pk)
    if not doc.zip_arhiva:
        raise Http404('Documentul nu e descărcat.')
    xml = ubl_parser.extrage_xml_din_zip(doc.zip_arhiva.open('rb').read())
    if not xml:
        raise Http404('Arhiva nu conține XML.')
    resp = HttpResponse(xml, content_type='application/xml')
    resp['Content-Disposition'] = f'attachment; filename="{doc.id_anaf}.xml"'
    return resp


@firma_necesara
def document_pdf(request, pk):
    doc = _doc(request, pk)
    continut = spv_sync.pdf_pentru(doc)
    if not continut:
        messages.error(request, doc.eroare or 'PDF-ul nu a putut fi generat (documentul nu e descărcat?).')
        return redirect('efactura:document_detaliu', pk=pk)
    nume = (doc.numar_factura or doc.id_anaf).replace(' ', '').replace('/', '-')
    resp = HttpResponse(continut, content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="{nume}.pdf"'
    return resp
