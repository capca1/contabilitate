"""Parser minimal UBL 2.1 / CIUS-RO pentru facturile din SPV.

Extrage din ZIP-ul ANAF (factura XML + `semnatura_*.xml`) câmpurile de listă:
număr, date, părți (furnizor/beneficiar cu CIF), monedă și valorile monetare
(fără TVA / TVA / total). Maparea BT: pkptooldjango `docs/vfp/Plan_Integrare_eFactura.md` §3.
Pentru pagina de detalii, `detalii_factura` parsează și liniile + cotele TVA.

Nu validează sigiliul MF (pas viitor).
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

NS = {
    'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
    'cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
}


def extrage_xml_din_zip(continut_zip: bytes) -> bytes:
    """Factura XML din arhivă (fișierul care NU e `semnatura_*`). '' dacă lipsește."""
    with zipfile.ZipFile(io.BytesIO(continut_zip)) as zf:
        for nume in zf.namelist():
            if nume.lower().endswith('.xml') and not nume.lower().startswith('semnatura'):
                return zf.read(nume)
    return b''


def _text(root, cale: str) -> str:
    el = root.find(cale, NS)
    return (el.text or '').strip() if el is not None and el.text else ''


def _decimal(raw: str):
    try:
        return Decimal(raw) if raw else None
    except (InvalidOperation, ValueError):
        return None


def _data(raw: str):
    try:
        return date.fromisoformat(raw[:10]) if raw else None
    except ValueError:
        return None


def _parte(root, container: str) -> tuple[str, str]:
    """(cif, nume) pentru AccountingSupplierParty / AccountingCustomerParty."""
    nume = (
        _text(root, f'cac:{container}/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName')
        or _text(root, f'cac:{container}/cac:Party/cac:PartyName/cbc:Name')
    )
    cif_raw = (
        _text(root, f'cac:{container}/cac:Party/cac:PartyTaxScheme/cbc:CompanyID')
        or _text(root, f'cac:{container}/cac:Party/cac:PartyLegalEntity/cbc:CompanyID')
    )
    cif = re.sub(r'\D', '', cif_raw)
    return cif, nume[:255]


def parseaza_factura(xml_bytes: bytes) -> dict:
    """Antetul facturii UBL (Invoice sau CreditNote) → dict de câmpuri model.

    Ridică ElementTree.ParseError la XML invalid — apelantul tratează.
    """
    root = ElementTree.fromstring(xml_bytes)
    e_credit_note = root.tag.endswith('}CreditNote')

    total_tva = _decimal(_text(root, 'cac:TaxTotal/cbc:TaxAmount'))
    fara_tva = _decimal(_text(root, 'cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount'))
    cu_tva = _decimal(_text(root, 'cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount')) \
        or _decimal(_text(root, 'cac:LegalMonetaryTotal/cbc:PayableAmount'))
    if e_credit_note:
        # Nota de credit scade — o afișăm cu semn negativ în listă.
        fara_tva = -fara_tva if fara_tva is not None else None
        total_tva = -total_tva if total_tva is not None else None
        cu_tva = -cu_tva if cu_tva is not None else None

    furnizor_cif, furnizor_nume = _parte(root, 'AccountingSupplierParty')
    beneficiar_cif, beneficiar_nume = _parte(root, 'AccountingCustomerParty')

    return {
        'numar_factura': _text(root, 'cbc:ID')[:64],
        'data_emitere': _data(_text(root, 'cbc:IssueDate')),
        # scadența: BT-9 (header); unii emitenți o pun doar în PaymentMeans (BT-9 dublat)
        'data_scadenta': (_data(_text(root, 'cbc:DueDate'))
                          or _data(_text(root, 'cac:PaymentMeans/cbc:PaymentDueDate'))),
        'moneda': _text(root, 'cbc:DocumentCurrencyCode')[:3],
        'furnizor_cif': furnizor_cif[:20],
        'furnizor_nume': furnizor_nume,
        'beneficiar_cif': beneficiar_cif[:20],
        'beneficiar_nume': beneficiar_nume,
        'valoare_fara_tva': fara_tva,
        'valoare_tva': total_tva,
        'valoare_totala': cu_tva,
        'e_credit_note': e_credit_note,
    }


# Coduri UM UN/ECE Rec. 20 frecvente pe facturile RO → etichetă lizibilă.
UM_UBL = {
    'C62': 'buc', 'H87': 'buc', 'EA': 'buc', 'KGM': 'kg', 'GRM': 'g', 'TNE': 't',
    'LTR': 'l', 'MLT': 'ml', 'MTR': 'm', 'MTK': 'm²', 'MTQ': 'm³', 'KWH': 'kWh',
    'DAY': 'zile', 'HUR': 'ore', 'MON': 'luni', 'SET': 'set', 'PR': 'pereche',
}


def _adresa(root, container: str) -> str:
    baza = f'cac:{container}/cac:Party/cac:PostalAddress'
    parti = [
        _text(root, f'{baza}/cbc:StreetName'),
        _text(root, f'{baza}/cbc:CityName'),
        _text(root, f'{baza}/cbc:CountrySubentity'),
        _text(root, f'{baza}/cac:Country/cbc:IdentificationCode'),
    ]
    return ', '.join(p for p in parti if p)


def detalii_factura(xml_bytes: bytes) -> dict:
    """Factura completă, lizibilă: antet + părți (cu adrese) + linii + cote TVA.

    Pentru pagina de detalii (`mesaj_detalii`) — parsare locală, fără apeluri
    ANAF. Ridică ElementTree.ParseError la XML invalid — apelantul tratează.
    """
    root = ElementTree.fromstring(xml_bytes)
    antet = parseaza_factura(xml_bytes)
    e_cn = antet['e_credit_note']
    tag_linie = 'cac:CreditNoteLine' if e_cn else 'cac:InvoiceLine'
    tag_cant = 'cbc:CreditedQuantity' if e_cn else 'cbc:InvoicedQuantity'

    linii = []
    for ln in root.findall(tag_linie, NS):
        cant_el = ln.find(tag_cant, NS)
        cant = _decimal((cant_el.text or '').strip()) if cant_el is not None else None
        um = cant_el.get('unitCode', '') if cant_el is not None else ''
        linii.append({
            'pozitie': _text(ln, 'cbc:ID'),
            'denumire': _text(ln, 'cac:Item/cbc:Name'),
            'descriere': _text(ln, 'cac:Item/cbc:Description'),
            'cantitate': cant,
            'um': UM_UBL.get(um, um),
            'pret_unitar': _decimal(_text(ln, 'cac:Price/cbc:PriceAmount')),
            'valoare': _decimal(_text(ln, 'cbc:LineExtensionAmount')),
            'cota_tva': _decimal(_text(ln, 'cac:Item/cac:ClassifiedTaxCategory/cbc:Percent')),
        })

    cote_tva = [{
        'cota': _decimal(_text(st, 'cac:TaxCategory/cbc:Percent')),
        'baza': _decimal(_text(st, 'cbc:TaxableAmount')),
        'tva': _decimal(_text(st, 'cbc:TaxAmount')),
    } for st in root.findall('cac:TaxTotal/cac:TaxSubtotal', NS)]

    return {
        **antet,
        'furnizor_adresa': _adresa(root, 'AccountingSupplierParty'),
        'beneficiar_adresa': _adresa(root, 'AccountingCustomerParty'),
        'iban_furnizor': iban_furnizor(xml_bytes),
        'plata': date_plata(xml_bytes),
        'note': [n.text.strip() for n in root.findall('cbc:Note', NS) if n.text],
        'linii': linii,
        'cote_tva': cote_tva,
        'de_plata': _decimal(_text(root, 'cac:LegalMonetaryTotal/cbc:PayableAmount')),
    }


def iban_furnizor(xml_bytes: bytes) -> str:
    """IBAN-ul de plată al furnizorului din factură (BT-84, contul indicat pe factură).

    `cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID`. Întoarce IBAN-ul normalizat
    (fără spații, uppercase) sau '' dacă lipsește. Sursă preferată pentru
    `TargetAccountNumber` la exportul bancar (mai exact decât datele-master).
    """
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError:
        return ''
    raw = _text(root, 'cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID')
    return re.sub(r'\s+', '', raw).upper()


def tip_transformare(xml_bytes: bytes) -> str:
    """Standardul pentru serviciul XmlToPdf: FACT1 (Invoice) sau FCN (CreditNote)."""
    try:
        root = ElementTree.fromstring(xml_bytes)
        return 'FCN' if root.tag.endswith('}CreditNote') else 'FACT1'
    except ElementTree.ParseError:
        return 'FACT1'


# Coduri UNCL4461 (mijloc de plată) frecvente pe facturile RO.
MOD_PLATA = {
    '1': 'Nespecificat', '10': 'Numerar', '20': 'Cec', '30': 'Transfer bancar (credit)', '31': 'Debit direct',
    '42': 'Plată în cont bancar', '48': 'Card bancar', '49': 'Debit direct', '54': 'Card de credit',
    '55': 'Card de debit', '57': 'Ordin permanent', '58': 'Transfer SEPA', '59': 'Debit direct SEPA',
    'ZZZ': 'Alt mijloc',
}


def date_plata(xml_bytes: bytes) -> dict:
    """Datele de plată ale facturii: conturi/mijloace de plată, referință, scadență, termeni, sumă.

    `conturi` = lista PaymentMeans (poate fi mai mult de un cont). Câmpurile simple (`iban`, `titular`,
    `referinta`, `mod`) vin din primul mijloc de plată, pentru listă și căutare.
    """
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError:
        return {}
    conturi = []
    for pm in root.findall('cac:PaymentMeans', NS):
        cod = _text(pm, 'cbc:PaymentMeansCode')
        cont = pm.find('cac:PayeeFinancialAccount', NS)
        iban = re.sub(r'\s+', '', _text(cont, 'cbc:ID')).upper() if cont is not None else ''
        conturi.append({
            'cod': cod,
            'mod': MOD_PLATA.get(cod, _text(pm, 'cbc:PaymentMeansCode') and f'Cod {cod}') or '',
            'iban': iban,
            'titular': _text(cont, 'cbc:Name') if cont is not None else '',
            'bic': _text(cont, 'cac:FinancialInstitutionBranch/cbc:ID') if cont is not None else '',
            'banca': _text(cont, 'cac:FinancialInstitutionBranch/cbc:Name') if cont is not None else '',
            'referinta': _text(pm, 'cbc:PaymentID'),
            'scadenta': _data(_text(pm, 'cbc:PaymentDueDate')),
        })
    termeni = [n.text.strip() for n in root.findall('cac:PaymentTerms/cbc:Note', NS) if n.text and n.text.strip()]
    prim = conturi[0] if conturi else {}
    return {
        'conturi': conturi,
        'termeni': termeni,
        'iban': prim.get('iban', ''),
        'titular': prim.get('titular', ''),
        'referinta': prim.get('referinta', ''),
        'mod': prim.get('mod', ''),
        'scadenta': (_data(_text(root, 'cbc:DueDate')) or prim.get('scadenta')),
        'de_plata': _decimal(_text(root, 'cac:LegalMonetaryTotal/cbc:PayableAmount')),
        'moneda': _text(root, 'cbc:DocumentCurrencyCode'),
        'nota': [n.text.strip() for n in root.findall('cbc:Note', NS) if n.text and n.text.strip()],
    }
