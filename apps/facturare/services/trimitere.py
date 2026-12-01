"""Trimiterea facturilor emise către e-Factura ANAF + urmărirea stării."""
from __future__ import annotations

from django.core.files.base import ContentFile
from django.utils import timezone

from apps.efactura.services import fctel_client, token_vault

from ..models import Factura
from . import ubl

REZULTAT_STARI = {'ok': 'ok', 'nok': 'nok'}


def trimite(factura: Factura) -> tuple[bool, str]:
    """Generează UBL, îl urcă la ANAF și salvează `id_incarcare`. (ok, mesaj)."""
    if not factura.emisa:
        return False, 'Factura nu este emisă.'
    if factura.stare_anaf in ('in_prelucrare', 'ok'):
        return False, 'Factura a fost deja trimisă.'

    token = token_vault.get_valid_token(factura.firma)
    if token is None:
        return False, ('Nu există un token ANAF valid pentru această firmă. '
                       'Autorizează firma cu certificatul din pagina „Conectare ANAF".')
    try:
        xml = ubl.construieste_xml(factura)
    except ubl.EroareUBL as exc:
        _marcheaza_eroare(factura, str(exc))
        return False, str(exc)

    factura.xml_trimis.save(f'{factura.cod_fisier}.xml', ContentFile(xml), save=False)
    b2c = factura.client.tip == 'fizica'
    extern = factura.client.tara != 'RO'
    res = fctel_client.upload(token, factura.firma.cif, xml,
                              standard='CN' if factura.tip == '381' else 'UBL',
                              b2c=b2c, extern=extern, mediu=factura.firma.mediu_anaf)
    factura.trimisa_la = timezone.now()
    factura.mediu_trimitere = factura.firma.mediu_anaf
    if res.ok:
        factura.stare_anaf = 'in_prelucrare'
        factura.id_incarcare = res.id_incarcare
        factura.erori_anaf = ''
        factura.save()
        factura.genereaza_pdf()          # PDF-ul include indexul de încărcare ANAF
        return True, f'Trimisă la ANAF (index încărcare {res.id_incarcare}).'
    _marcheaza_eroare(factura, res.error)
    return False, res.error


def _marcheaza_eroare(factura, mesaj):
    factura.stare_anaf = 'eroare'
    factura.erori_anaf = mesaj[:4000]
    factura.save()


def verifica_stare(factura: Factura) -> tuple[bool, str]:
    """Interoghează stareMesaj; la ok/nok descarcă ZIP-ul semnat MF (dovada legală)."""
    if not factura.id_incarcare:
        return False, 'Factura nu are index de încărcare.'
    token = token_vault.get_valid_token(factura.firma)
    if token is None:
        return False, 'Token ANAF indisponibil — reautorizează.'
    st = fctel_client.stare_mesaj(token, factura.id_incarcare, mediu=factura.firma.mediu_anaf)
    factura.verificata_la = timezone.now()
    if not st.ok:
        factura.save(update_fields=['verificata_la'])
        return False, st.error

    if st.stare == 'in prelucrare':
        factura.stare_anaf = 'in_prelucrare'
        factura.save(update_fields=['stare_anaf', 'verificata_la'])
        return True, 'Încă în prelucrare la ANAF.'
    if st.stare in REZULTAT_STARI:
        factura.stare_anaf = REZULTAT_STARI[st.stare]
        factura.id_descarcare = st.id_descarcare
        if st.id_descarcare:
            dl = fctel_client.descarcare(token, st.id_descarcare, mediu=factura.firma.mediu_anaf)
            if dl['ok']:
                factura.zip_raspuns.save(f'{factura.id_incarcare}.zip', ContentFile(dl['continut']), save=False)
                if st.stare == 'nok':
                    factura.erori_anaf = extrage_erori(dl['continut'])
            else:
                factura.erori_anaf = f'Descărcare răspuns eșuată: {dl["error"]}'
        factura.save()
        return True, 'Validată de ANAF.' if st.stare == 'ok' else 'Respinsă de ANAF — vezi erorile.'
    # „XML cu erori nepreluat de sistem" sau altă stare
    factura.stare_anaf = 'eroare'
    factura.erori_anaf = st.stare
    factura.save()
    return True, f'Stare ANAF: {st.stare}'


def extrage_erori(continut_zip: bytes) -> str:
    """Mesajele de eroare din răspunsul ANAF (XML `<Error errorMessage=…>` din ZIP)."""
    import io
    import zipfile

    from lxml import etree
    mesaje = []
    try:
        with zipfile.ZipFile(io.BytesIO(continut_zip)) as zf:
            for nume in zf.namelist():
                if nume.lower().endswith('.xml') and not nume.lower().startswith('semnatura'):
                    root = etree.fromstring(zf.read(nume))
                    mesaje += [e.get('errorMessage') for e in root.iter() if e.get('errorMessage')]
    except (zipfile.BadZipFile, etree.XMLSyntaxError):
        return 'Răspuns ANAF ilizibil.'
    return '\n'.join(mesaje)
