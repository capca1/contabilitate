"""Factura PDF (A4) după modelul folosit de aplicațiile e-Factura: antet cu număr, blocuri
Furnizor/Client, tabel de linii, total, index de încărcare ANAF, chenar de expediție.

Fontul Roboto (pachetul `font-roboto`) are diacriticele românești (ș, ț, ă, â, î).
Firmele plătitoare de TVA primesc în plus coloanele „TVA" și defalcarea pe cote.
"""
from __future__ import annotations

import io
from decimal import Decimal

from django.core.files.base import ContentFile
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ALBASTRU = colors.HexColor('#1f4e9c')
GRI = colors.HexColor('#dddddd')
_FONT_OK = False


def _fonturi():
    global _FONT_OK
    if _FONT_OK:
        return
    from font_roboto import Roboto, RobotoBold
    pdfmetrics.registerFont(TTFont('Roboto', Roboto))
    pdfmetrics.registerFont(TTFont('Roboto-Bold', RobotoBold))
    pdfmetrics.registerFontFamily('Roboto', normal='Roboto', bold='Roboto-Bold')
    _FONT_OK = True


def _stil():
    base = dict(fontName='Roboto', fontSize=9, leading=12)
    return {
        'n': ParagraphStyle('n', **base),
        'b': ParagraphStyle('b', **{**base, 'fontName': 'Roboto-Bold'}),
        'nume': ParagraphStyle('nume', **{**base, 'fontName': 'Roboto-Bold', 'fontSize': 11, 'leading': 14}),
        'titlu': ParagraphStyle('titlu', **{**base, 'fontName': 'Roboto-Bold', 'fontSize': 17, 'leading': 20}),
        'titlu_r': ParagraphStyle('titlu_r', **{**base, 'fontName': 'Roboto-Bold', 'fontSize': 17, 'leading': 20,
                                                'alignment': TA_RIGHT}),
        'r': ParagraphStyle('r', **{**base, 'alignment': TA_RIGHT}),
        'rb': ParagraphStyle('rb', **{**base, 'fontName': 'Roboto-Bold', 'alignment': TA_RIGHT}),
        'total': ParagraphStyle('total', **{**base, 'fontName': 'Roboto-Bold', 'fontSize': 12, 'leading': 15,
                                            'alignment': TA_RIGHT}),
        'mic': ParagraphStyle('mic', **{**base, 'fontSize': 8, 'leading': 10}),
    }


def _esc(text) -> str:
    return (str(text or '')).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('\n', '<br/>')


def _num(x, zecimale=2) -> str:
    return f'{Decimal(x):.{zecimale}f}'


def _cantitate(x) -> str:
    s = f'{Decimal(x):.3f}'.rstrip('0').rstrip('.')
    return s or '0'


class _CanvasNumerotat(canvas.Canvas):
    """„Pagina x din y" — două treceri."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._pagini = []

    def showPage(self):
        self._pagini.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pagini)
        for stare in self._pagini:
            self.__dict__.update(stare)
            self.setFont('Roboto', 9)
            self.drawCentredString(A4[0] / 2, 14 * mm, f'Pagina {self._pageNumber} din {total}')
            super().showPage()
        super().save()


def _bloc(rows, st, latime):
    """Tabel etichetă/valoare fără chenar."""
    data = [[Paragraph(f'<b>{_esc(e)}</b>', st['n']), Paragraph(_esc(v), st['n'])] for e, v in rows if v not in (None, '')]
    t = Table(data, colWidths=[latime * 0.30, latime * 0.70])
    t.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                           ('TOPPADDING', (0, 0), (-1, -1), 1), ('BOTTOMPADDING', (0, 0), (-1, -1), 1)]))
    return t


def _judet(cod: str) -> str:
    from apps.firme.models import JUDETE
    return dict(JUDETE).get(cod, cod or '')


def _tara(cod: str) -> str:
    return {'RO': 'ROMANIA'}.get((cod or '').upper(), cod or '')


def construieste_pdf(factura) -> bytes:
    """PDF-ul facturii ca bytes. Funcționează și pentru ciorne (număr „ciornă")."""
    _fonturi()
    st = _stil()
    firma, client = factura.firma, factura.client
    calc = factura.calculeaza()
    platitor = firma.platitor_tva
    moneda = factura.moneda
    buf = io.BytesIO()
    marg = 15 * mm
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=marg, rightMargin=marg, topMargin=14 * mm,
                            bottomMargin=24 * mm, title=f'Factura {factura.numar_afisat}',
                            author=firma.denumire)
    w = A4[0] - 2 * marg
    el = []

    # ── Antet (dreapta) ────────────────────────────────────────────────────
    scadenta = factura.data_scadenta or factura.data_emitere
    titlu = 'Notă de credit' if factura.tip == '381' else 'Factura'
    cap = Table([[Paragraph(titlu, st['titlu']), Paragraph(_esc(factura.numar_afisat), st['titlu_r'])]],
                colWidths=[w * 0.25, w * 0.25])
    cap.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, 0), 1.2, ALBASTRU), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                             ('RIGHTPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
    date = [Paragraph(f'Data emiterii: {factura.data_emitere:%d.%m.%Y}', st['n']),
            Paragraph(f'Termen plata: {scadenta:%d.%m.%Y}', st['n'])]
    if factura.tip == '381' and factura.factura_origine:
        date.append(Paragraph(f'Storno la factura: {_esc(factura.factura_origine.numar_afisat)}', st['n']))
    antet = Table([['', cap], ['', date]], colWidths=[w * 0.5, w * 0.5])
    antet.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                               ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 1), (-1, 1), 6)]))
    el += [antet, Spacer(1, 10)]

    # ── Furnizor | Client ─────────────────────────────────────────────────
    lat = w * 0.48
    adr_f = ', '.join(x for x in [firma.adresa, firma.oras, _judet(firma.judet)] if x)
    furn = [Paragraph('<b>Furnizor:</b>', st['n']), Paragraph(_esc(firma.denumire), st['nume']), Spacer(1, 6),
            _bloc([('Reg. com.:', firma.reg_com), ('CIF:', firma.cif_tva), ('Adresa:', adr_f),
                   ('Tel.:', firma.telefon),
                   ('Capital social:', firma.capital_social), ('IBAN:', firma.iban), ('Banca:', firma.banca)],
                  st, lat)]
    adr_c = ', '.join(x for x in [client.adresa, client.oras] if x)
    cli = [Paragraph('<b>Client:</b>', st['n']), Paragraph(_esc(client.denumire), st['nume']), Spacer(1, 6),
           _bloc([('Reg. com.:', client.reg_com), ('CIF:', client.cif_tva if client.tip == 'juridica' else ''),
                  ('CNP:', client.cif if client.tip == 'fizica' else ''), ('Adresa:', adr_c),
                  ('Judet:', _judet(client.judet)), ('Tara:', _tara(client.tara)),
                  ('Email:', client.email), ('Tel.:', client.telefon)], st, lat)]
    parti = Table([[furn, cli]], colWidths=[w * 0.52, w * 0.48])
    parti.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                               ('RIGHTPADDING', (0, 0), (-1, -1), 6)]))
    el += [parti, Spacer(1, 12)]

    # ── Linii ─────────────────────────────────────────────────────────────
    if platitor:
        antet_t = ['Nr.', 'Denumire produs/serviciu', 'U.M.', 'Cant.', f'Pret unitar\n({moneda})',
                   f'Valoare\n({moneda})', 'TVA\n%', f'TVA\n({moneda})']
        cw = [w * 0.05, w * 0.34, w * 0.07, w * 0.08, w * 0.15, w * 0.13, w * 0.07, w * 0.11]
    else:
        antet_t = ['Nr.', 'Denumire produs/serviciu', 'U.M.', 'Cant.', f'Pret unitar\n({moneda})',
                   f'Valoare\n({moneda})']
        cw = [w * 0.07, w * 0.41, w * 0.08, w * 0.09, w * 0.18, w * 0.17]
    rows = [[Paragraph(_esc(h).replace('&lt;br/&gt;', '<br/>'), st['b'] if i < 4 else st['rb'])
             for i, h in enumerate(antet_t)]]
    um = dict(factura.linii.model.UM)
    for i, l in enumerate(factura.linii_ordonate(), start=1):
        r = [Paragraph(str(i), st['n']), Paragraph(_esc(l.denumire), st['n']),
             Paragraph(_esc(um.get(l.um, l.um) + ('.' if l.um == 'H87' else '')), st['n']),
             Paragraph(_cantitate(l.cantitate), st['n']),
             Paragraph(_num(l.pret_unitar), st['r']), Paragraph(_num(l.valoare_neta), st['r'])]
        if platitor:
            r += [Paragraph(f'{l.cota_tva:.0f}', st['r']), Paragraph(_num(l.valoare_tva), st['r'])]
        rows.append(r)
    tl = Table(rows, colWidths=cw, repeatRows=1)
    tl.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, 0), 1.2, ALBASTRU), ('LINEBELOW', (0, 0), (-1, 0), 1.2, ALBASTRU),
        ('LINEBELOW', (0, 1), (-1, -1), 0.4, GRI), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
    el += [tl, Spacer(1, 8)]

    # ── Totaluri ──────────────────────────────────────────────────────────
    tot = []
    if platitor:
        for d in calc['defalcare']:
            tot.append([Paragraph(f'Baza TVA {d["cota"]:.0f}%', st['r']), Paragraph(_num(d['baza']), st['r'])])
            tot.append([Paragraph(f'TVA {d["cota"]:.0f}%', st['r']), Paragraph(_num(d['tva']), st['r'])])
        tot.append([Paragraph('Total fara TVA', st['r']), Paragraph(_num(calc['fara_tva']), st['r'])])
        tot.append([Paragraph('Total TVA', st['r']), Paragraph(_num(calc['tva']), st['r'])])
    tot.append([Paragraph('Total plata', st['total']), Paragraph(f'{_num(calc["total"])} {moneda}', st['total'])])
    tt = Table(tot, colWidths=[w * 0.22, w * 0.20], hAlign='RIGHT')
    tt.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 3),
                            ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
    el += [KeepTogether(tt), Spacer(1, 14)]

    # ── Mențiuni ──────────────────────────────────────────────────────────
    ment = []
    if factura.observatii:
        ment.append(Paragraph(_esc(factura.observatii), st['n']))
    if factura.id_incarcare:
        ment.append(Paragraph(f'Index incarcare ANAF: {_esc(factura.id_incarcare)}', st['n']))
    ment.append(Paragraph('Factura poate circula fără ștampilă și semnătură conform Legii nr. 227/2015, '
                          'art. 319, alin. (29).', st['n']))
    el += [KeepTogether(ment), Spacer(1, 12)]

    # ── Chenar expediție ──────────────────────────────────────────────────
    intocmit = [Paragraph('<b>Intocmit de:</b>', st['mic']), Paragraph(_esc(firma.intocmit_de or '-'), st['mic']),
                Paragraph(f'CNP: {_esc(firma.intocmit_cnp or "-")}', st['mic'])]
    exped = [Paragraph('<b>Date privind expeditia:</b>', st['mic']),
             Paragraph('Numele delegatului: -, CI: -. -. Expediere la data de .........., ora .....', st['mic'])]
    semn = [Paragraph('<b>Semnatura de primire:</b>', st['mic'])]
    chenar = Table([[intocmit, exped, semn]], colWidths=[w * 0.22, w * 0.52, w * 0.26])
    chenar.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 1.2, ALBASTRU), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                ('LEFTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 6),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 12)]))
    el.append(KeepTogether(chenar))

    doc.build(el, canvasmaker=_CanvasNumerotat)
    return buf.getvalue()


def nume_fisier(factura) -> str:
    return f'Factura{factura.cod_fisier}.pdf'


def salveaza_pdf(factura) -> bytes:
    """Generează și stochează PDF-ul (înlocuiește unul existent). Returnează bytes."""
    continut = construieste_pdf(factura)
    if factura.pdf_fisier:
        factura.pdf_fisier.delete(save=False)
    factura.pdf_fisier.save(nume_fisier(factura), ContentFile(continut), save=False)
    factura.save(update_fields=['pdf_fisier', 'actualizat_la'])
    return continut
