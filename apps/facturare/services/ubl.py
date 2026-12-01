"""Generator UBL 2.1 / CIUS-RO pentru factura emisă (BT-urile EN 16931 + CIUS-RO).

Categorii TVA: `S` (standard, cota > 0), `Z` (cota 0 pentru plătitor), `O` (firma
emitentă nu e plătitoare de TVA — „în afara sferei TVA"). Cotele > 0 la un emitent
neplătitor sunt refuzate (eroare de validare locală).

Notă: cazurile speciale (taxare inversă `AE`, scutiri `E`, intracomunitar `K`)
nu sunt acoperite în prima fază.
"""
from __future__ import annotations

from decimal import Decimal

from lxml import etree

NS_INV = 'urn:oasis:names:specification:ubl:schema:xsd:Invoice-2'
NS_CN = 'urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2'
NS_CAC = 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2'
NS_CBC = 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2'
CUSTOMIZATION = 'urn:cen.eu:en16931:2017#compliant#urn:efactura.mfinante.ro:CIUS-RO:1.0.1'


class EroareUBL(ValueError):
    """Factura nu poate fi transpusă în UBL (date lipsă/incoerente)."""


def _el(parent, ns, tag, text=None, **attrs):
    e = etree.SubElement(parent, f'{{{ns}}}{tag}', **attrs)
    if text is not None:
        e.text = str(text)
    return e


def _cbc(parent, tag, text=None, **attrs):
    return _el(parent, NS_CBC, tag, text, **attrs)


def _cac(parent, tag):
    return _el(parent, NS_CAC, tag)


def _amt(parent, tag, val, moneda):
    return _cbc(parent, tag, f'{Decimal(val):.2f}', currencyID=moneda)


def _categorie(firma_platitoare: bool, cota: Decimal) -> str:
    if not firma_platitoare:
        return 'O'
    return 'S' if cota > 0 else 'Z'


def _adresa(parent, tag, strada, oras, judet, cod_postal, tara):
    pa = _cac(parent, tag)
    _cbc(pa, 'StreetName', strada)
    _cbc(pa, 'CityName', oras)
    if cod_postal:
        _cbc(pa, 'PostalZone', cod_postal)
    _cbc(pa, 'CountrySubentity', judet)
    _cbc(_cac(pa, 'Country'), 'IdentificationCode', tara)


def _tax_scheme(parent):
    ts = _cac(parent, 'TaxScheme')
    _cbc(ts, 'ID', 'VAT')


def _parte_vanzator(root, firma):
    party = _cac(_cac(root, 'AccountingSupplierParty'), 'Party')
    _cbc(_cac(party, 'PartyName'), 'Name', firma.denumire)
    _adresa(party, 'PostalAddress', firma.adresa, firma.oras, firma.judet, firma.cod_postal, 'RO')
    if firma.platitor_tva:
        pts = _cac(party, 'PartyTaxScheme')
        _cbc(pts, 'CompanyID', f'RO{firma.cif}')
        _tax_scheme(pts)
    le = _cac(party, 'PartyLegalEntity')
    _cbc(le, 'RegistrationName', firma.denumire)
    # Plătitor: nr. Reg. Com. (CUI-ul e în PartyTaxScheme). Neplătitor: CUI-ul e singurul identificator.
    _cbc(le, 'CompanyID', (firma.reg_com or firma.cif) if firma.platitor_tva else firma.cif)
    if firma.telefon:                       # e-mailul emitentului nu se trimite la ANAF
        _cbc(_cac(party, 'Contact'), 'Telephone', firma.telefon)


def _parte_cumparator(root, client, vanzator_platitor=True):
    party = _cac(_cac(root, 'AccountingCustomerParty'), 'Party')
    _cbc(_cac(party, 'PartyName'), 'Name', client.denumire)
    _adresa(party, 'PostalAddress', client.adresa, client.oras, client.judet, '', client.tara)
    # BR-O-02: la vânzător neplătitor (categoria O) factura NU poate conține codul de TVA
    # al cumpărătorului; acesta e identificat prin CUI în PartyLegalEntity.
    if client.tip == 'juridica' and client.cif and vanzator_platitor:
        pts = _cac(party, 'PartyTaxScheme')
        _cbc(pts, 'CompanyID', client.cif_tva)
        _tax_scheme(pts)
    le = _cac(party, 'PartyLegalEntity')
    _cbc(le, 'RegistrationName', client.denumire)
    if client.tip == 'juridica':
        if vanzator_platitor:
            _cbc(le, 'CompanyID', client.reg_com or client.cif)
        else:
            _cbc(le, 'CompanyID', client.cif_tva)
    elif client.cif:
        _cbc(le, 'CompanyID', client.cif)


def construieste_xml(factura) -> bytes:
    """UBL Invoice (380) sau CreditNote (381) pentru o factură emisă."""
    if not factura.emisa:
        raise EroareUBL('Factura trebuie emisă (cu număr alocat) înainte de generarea XML.')
    firma, client = factura.firma, factura.client
    linii = list(factura.linii_ordonate())
    if not linii:
        raise EroareUBL('Factura nu are linii.')
    if not firma.platitor_tva and any(l.cota_tva > 0 for l in linii):
        raise EroareUBL('Firma emitentă nu este plătitoare de TVA: toate liniile trebuie să aibă TVA 0%.')
    if client.tip == 'juridica' and not client.cif:
        raise EroareUBL('Clientul persoană juridică nu are CUI.')

    credit = factura.tip == '381'
    ns_root = NS_CN if credit else NS_INV
    nume_root = 'CreditNote' if credit else 'Invoice'
    root = etree.Element(f'{{{ns_root}}}{nume_root}',
                         nsmap={None: ns_root, 'cac': NS_CAC, 'cbc': NS_CBC})
    mon = factura.moneda
    calc = factura.calculeaza()

    _cbc(root, 'CustomizationID', CUSTOMIZATION)
    _cbc(root, 'ID', factura.numar_complet)
    _cbc(root, 'IssueDate', factura.data_emitere.isoformat())
    if not credit and factura.data_scadenta:
        _cbc(root, 'DueDate', factura.data_scadenta.isoformat())
    if not credit:
        _cbc(root, 'InvoiceTypeCode', '380')
    if factura.observatii:
        _cbc(root, 'Note', factura.observatii[:500])
    _cbc(root, 'DocumentCurrencyCode', mon)

    if credit and factura.factura_origine and factura.factura_origine.emisa:
        br = _cac(root, 'BillingReference')
        ir = _cac(br, 'InvoiceDocumentReference')
        _cbc(ir, 'ID', factura.factura_origine.numar_complet)
        _cbc(ir, 'IssueDate', factura.factura_origine.data_emitere.isoformat())

    _parte_vanzator(root, firma)
    _parte_cumparator(root, client, firma.platitor_tva)

    if firma.iban:
        pm = _cac(root, 'PaymentMeans')
        _cbc(pm, 'PaymentMeansCode', '42')
        _cbc(_cac(pm, 'PayeeFinancialAccount'), 'ID', firma.iban.replace(' ', ''))

    if factura.total > 0 and not credit and not factura.data_scadenta:
        pt = _cac(root, 'PaymentTerms')       # BR-CO-25: scadență SAU termen de plată
        _cbc(pt, 'Note', 'Plata la emiterea facturii')

    # TVA: un TaxSubtotal per cotă
    tt = _cac(root, 'TaxTotal')
    _amt(tt, 'TaxAmount', calc['tva'], mon)
    for d in calc['defalcare']:
        cat = _categorie(firma.platitor_tva, d['cota'])
        st = _cac(tt, 'TaxSubtotal')
        _amt(st, 'TaxableAmount', d['baza'], mon)
        _amt(st, 'TaxAmount', d['tva'], mon)
        tc = _cac(st, 'TaxCategory')
        _cbc(tc, 'ID', cat)
        if cat in ('S', 'Z'):
            _cbc(tc, 'Percent', f"{d['cota']:.2f}")
        if cat == 'O':
            _cbc(tc, 'TaxExemptionReason', 'Neplătitor de TVA')
        _tax_scheme(tc)

    lm = _cac(root, 'LegalMonetaryTotal')
    _amt(lm, 'LineExtensionAmount', calc['fara_tva'], mon)
    _amt(lm, 'TaxExclusiveAmount', calc['fara_tva'], mon)
    _amt(lm, 'TaxInclusiveAmount', calc['total'], mon)
    _amt(lm, 'PayableAmount', calc['total'], mon)

    tag_linie = 'CreditNoteLine' if credit else 'InvoiceLine'
    tag_qty = 'CreditedQuantity' if credit else 'InvoicedQuantity'
    for i, l in enumerate(linii, start=1):
        ln = _cac(root, tag_linie)
        _cbc(ln, 'ID', i)
        _cbc(ln, tag_qty, f'{l.cantitate:.3f}', unitCode=l.um)
        _amt(ln, 'LineExtensionAmount', l.valoare_neta, mon)
        item = _cac(ln, 'Item')
        _cbc(item, 'Name', l.denumire[:200])
        ctc = _cac(item, 'ClassifiedTaxCategory')
        cat = _categorie(firma.platitor_tva, l.cota_tva)
        _cbc(ctc, 'ID', cat)
        if cat in ('S', 'Z'):
            _cbc(ctc, 'Percent', f'{l.cota_tva:.2f}')
        _tax_scheme(ctc)
        _cbc(_cac(ln, 'Price'), 'PriceAmount', f'{l.pret_unitar:.4f}', currencyID=mon)

    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', pretty_print=True)
