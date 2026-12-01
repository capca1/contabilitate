"""Pachetul ZIP pentru contabil: foldere pe categorii + index CSV + lista lipsurilor.

Include și documentele externe (bonuri, scanări) ale lunii sau alocate plăților lunii. Fiecare pachet generat/trimis se
arhivează pe server (`PachetDosar`); pentru e-mail, peste limită pachetul se împarte în volume.
"""
from __future__ import annotations

import csv
import io
import logging
import re
import zipfile
from dataclasses import dataclass, field

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.mail import EmailMessage
from django.utils import timezone

from apps.efactura.services import spv_sync, ubl_parser

from ..models import PachetDosar, TrimitereDosar
from . import documente as sd
from . import lipsuri

logger = logging.getLogger(__name__)
LUNI = ['', 'ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august',
        'septembrie', 'octombrie', 'noiembrie', 'decembrie']


def _slug(text, maxim=60) -> str:
    t = re.sub(r'[^\w.-]+', '_', str(text or '').strip(), flags=re.UNICODE).strip('_')
    return (t or 'fisier')[:maxim]


def eticheta_luna(luna) -> str:
    return f'{LUNI[luna.month]} {luna.year}'


def _citeste(field) -> bytes:
    try:
        with field.open('rb') as f:
            return f.read()
    except (FileNotFoundError, ValueError):
        return b''


@dataclass
class Continut:
    entries: list = field(default_factory=list)
    index: list = field(default_factory=list)
    lipsuri_txt: str = ''
    nr_lipsuri: int = 0
    avertizari: list = field(default_factory=list)

    @property
    def nr_fisiere(self) -> int:
        return len(self.entries)


def colecteaza(firma, luna) -> Continut:
    a = lipsuri.analizeaza(firma, luna)
    c = Continut()

    def adauga(cale, continut, categorie, document, data='', partener='', suma='', moneda='', stare=''):
        if not continut:
            c.avertizari.append(f'{document}: fișierul nu a putut fi citit')
            return
        c.entries.append((cale, continut))
        c.index.append([categorie, document, data, partener, suma, moneda, cale, stare])

    for f in a['emise']:
        baza = f'01_Facturi_emise/{f.cod_fisier}_{_slug(f.client.denumire, 30)}'
        adauga(f'{baza}.pdf', _citeste(f.pdf_fisier), 'Factură emisă', f.cod_fisier, f.data_emitere.isoformat(),
               f.client.denumire, f'{f.total}', f.moneda, f.get_stare_anaf_display())
        if f.xml_trimis:
            adauga(f'{baza}.xml', _citeste(f.xml_trimis), 'Factură emisă (XML)', f.cod_fisier,
                   f.data_emitere.isoformat(), f.client.denumire, f'{f.total}', f.moneda, f.get_stare_anaf_display())
        if f.zip_raspuns:
            adauga(f'{baza}_ANAF.zip', _citeste(f.zip_raspuns), 'Factură emisă (ZIP semnat MF)', f.cod_fisier,
                   f.data_emitere.isoformat(), f.client.denumire, f'{f.total}', f.moneda, f.get_stare_anaf_display())

    for d in a['primite']:
        if not d.zip_arhiva:
            c.avertizari.append(f'Factura primită {d.numar_factura or d.id_anaf} nu e descărcată')
            continue
        baza = f'02_Facturi_primite/{_slug(d.furnizor_nume or d.cif_emitent, 30)}_{_slug(d.numar_factura or d.id_anaf, 30)}'
        pdf = b''
        try:
            pdf = spv_sync.pdf_pentru(d)
        except Exception:
            logger.exception('PDF factură primită %s', d.pk)
        data = d.data_emitere.isoformat() if d.data_emitere else ''
        if pdf:
            adauga(f'{baza}.pdf', pdf, 'Factură primită', d.numar_factura, data, d.furnizor_nume,
                   f'{d.valoare_totala or ""}', d.moneda, 'e-Factura')
        else:
            c.avertizari.append(f'PDF indisponibil pentru {d.numar_factura or d.id_anaf}; se include XML-ul')
        adauga(f'{baza}.xml', ubl_parser.extrage_xml_din_zip(_citeste(d.zip_arhiva)), 'Factură primită (XML)',
               d.numar_factura, data, d.furnizor_nume, f'{d.valoare_totala or ""}', d.moneda, 'e-Factura')

    for d in a['pentru_pachet']:
        folder = d.get_tip_display().split(' (')[0].replace(' / ', '-').replace(' ', '_')
        stare = 'încărcat' if d.luna == luna else f'document din {eticheta_luna(d.luna)}, legat de plăți din luna aceasta'
        if d.citit_ocr:
            stare += ' (citit prin OCR)'
        adauga(f'03_Documente/{folder}/{sd.nume_arhiva(d)}', _citeste(d.fisier), d.get_tip_display(),
               d.descriere or d.numar or d.nume_original, d.data_document.isoformat() if d.data_document else '',
               d.partener, f'{d.suma or ""}', d.moneda, stare)

    from apps.banca.models import ExtrasPDF
    from apps.banca.services import extras_pdf as ep
    pdfuri = {e.cont_id: e for e in ExtrasPDF.objects.filter(firma=firma, luna=luna).select_related('cont')}
    cu_extras = set(ep.conturi_cu_tranzactii(firma, luna))
    for cont in ep.conturi_pentru_dosar(firma, luna):
        folder = f'04_Extrase_bancare/{_slug(cont.get_banca_display(), 20)}_{_slug(cont.iban, 34)}'
        nume = f'{luna:%Y-%m}_{_slug(cont.moneda, 3)}'
        e = pdfuri.get(cont.pk)
        if e:
            adauga(f'{folder}/{nume}_extras.pdf', _citeste(e.fisier), 'Extras bancar (PDF)', e.nume_original,
                   luna.isoformat(), cont.get_banca_display(), '', cont.moneda, e.get_verificare_display())
        elif cont in cu_extras:
            c.avertizari.append(f'Extrasul PDF pentru {cont.get_banca_display()} {cont.iban_scurt} lipsește')
        adauga(f'{folder}/{nume}_tranzactii.csv', ep.csv_luna(cont, luna), 'Extras bancar (CSV tranzacții)',
               f'{cont.iban} {luna:%Y-%m}', luna.isoformat(), cont.get_banca_display(), '', cont.moneda, 'din aplicație')

    deschise = [l for l in a['lipsuri'] if not l['justificata']]
    linii = [f'Dosar contabil — {firma.denumire} (CUI {firma.cif}) — {eticheta_luna(luna)}',
             f'Generat la {timezone.localtime():%d.%m.%Y %H:%M}', '', f'Documente incluse: {c.nr_fisiere}', '']
    linii.append(f'LIPSURI / ATENȚIE ({len(deschise)}):' if deschise else 'Nu există lipsuri deschise.')
    linii += [f'  - {l["titlu"]} — {l["detaliu"]}' for l in deschise]
    just = [l for l in a['lipsuri'] if l['justificata']]
    if just:
        linii += ['', 'JUSTIFICATE:'] + [f'  - {l["titlu"]} — motiv: {l["motiv"]}' for l in just]
    if c.avertizari:
        linii += ['', 'AVERTIZĂRI TEHNICE:'] + [f'  - {x}' for x in c.avertizari]
    c.lipsuri_txt = '\n'.join(linii) + '\n'
    c.nr_lipsuri = len(deschise)
    return c


def _index_csv(c: Continut) -> str:
    out = io.StringIO()
    w = csv.writer(out, delimiter=';')
    w.writerow(['Categorie', 'Document', 'Data', 'Partener', 'Suma', 'Moneda', 'Fisier', 'Stare'])
    w.writerows(c.index)
    return '﻿' + out.getvalue()


def _zip(entries, c: Continut | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for cale, continut in entries:
            z.writestr(cale, continut)
        if c is not None:
            z.writestr('00_Index.csv', _index_csv(c))
            z.writestr('00_Lipsuri.txt', c.lipsuri_txt)
    return buf.getvalue()


def _nume_zip(firma, luna, parte: str = '') -> str:
    return f'Dosar_{_slug(firma.denumire, 30)}_{luna:%Y-%m}{parte}.zip'


def construieste_zip(firma, luna) -> dict:
    """{continut, nr_fisiere, nr_lipsuri, nume, avertizari}. Un fișier lipsă de pe disc nu oprește exportul."""
    c = colecteaza(firma, luna)
    return {'continut': _zip(c.entries, c), 'nr_fisiere': c.nr_fisiere, 'nr_lipsuri': c.nr_lipsuri,
            'nume': _nume_zip(firma, luna), 'avertizari': c.avertizari}


def volume_pentru_email(firma, luna, c: Continut, limita: int) -> list[tuple[str, bytes]]:
    """Împarte pachetul în volume ≤ limită; indexul și lipsurile sunt în volumul 1.
    ValueError dacă un singur fișier depășește limita."""
    rezerva = len(_index_csv(c).encode()) + len(c.lipsuri_txt.encode()) + 4096
    marja = int(limita * 0.92)
    grupe, curent, dim = [], [], rezerva
    for cale, continut in c.entries:
        if len(continut) + 2048 > marja:
            raise ValueError(f'Fișierul „{cale.rsplit("/", 1)[-1]}" ({len(continut) / 1048576:.1f} MB) depășește limita '
                             f'de {limita // 1048576} MB a unui e-mail.')
        if curent and dim + len(continut) > marja:
            grupe.append(curent)
            curent, dim = [], 0
        curent.append((cale, continut))
        dim += len(continut)
    grupe.append(curent)
    nr = len(grupe)
    return [(_nume_zip(firma, luna, f'_partea{i + 1}-din-{nr}' if nr > 1 else ''), _zip(g, c if i == 0 else None))
            for i, g in enumerate(grupe)]


def arhiveaza(firma, luna, c: Continut, sursa: str, user=None, continut: bytes | None = None) -> PachetDosar:
    """Păstrează pe server (volumul de date) o copie a pachetului, grupat pe firmă și lună."""
    continut = continut if continut is not None else _zip(c.entries, c)
    p = PachetDosar(firma=firma, luna=luna, nume=_nume_zip(firma, luna), nr_fisiere=c.nr_fisiere, dimensiune=len(continut),
                    nr_lipsuri=c.nr_lipsuri, sursa=sursa, creat_de=user if getattr(user, 'pk', None) else None)
    p.fisier.save(f'{timezone.localtime():%Y%m%d-%H%M%S}_{p.nume}', ContentFile(continut), save=False)
    p.save()
    return p


def trimite_pe_email(firma, luna, catre: str, mesaj: str = '', user=None, automat: bool = False) -> tuple[bool, str]:
    """Trimite pachetul (în mai multe e-mailuri dacă depășește limita) și îl arhivează. Jurnalizează în `TrimitereDosar`."""
    if 'console' in settings.EMAIL_BACKEND and not settings.DEBUG:
        eroare = 'Serverul de e-mail nu este configurat (lipsește EMAIL_HOST în .env).'
        TrimitereDosar.objects.create(firma=firma, luna=luna, catre=catre, automat=automat, eroare=eroare,
                                      trimis_de=user if getattr(user, 'pk', None) else None)
        return False, eroare
    c = colecteaza(firma, luna)
    limita = int(getattr(settings, 'DOSAR_EMAIL_MAX_MB', 20)) * 1024 * 1024
    jurnal = TrimitereDosar(firma=firma, luna=luna, catre=catre, nr_fisiere=c.nr_fisiere, nr_lipsuri=c.nr_lipsuri,
                            automat=automat, trimis_de=user if getattr(user, 'pk', None) else None)
    try:
        volume = volume_pentru_email(firma, luna, c, limita)
    except ValueError as exc:
        jurnal.eroare = str(exc)
        jurnal.save()
        return False, jurnal.eroare
    jurnal.dimensiune = sum(len(b) for _, b in volume)
    jurnal.pachet = arhiveaza(firma, luna, c, 'trimitere', user)
    nr = len(volume)
    try:
        for i, (nume, continut) in enumerate(volume, start=1):
            corp = (mesaj.strip() + '\n\n' if mesaj.strip() and i == 1 else '') + (
                f'Bună ziua,\n\nVă transmit documentele {firma.denumire} (CUI {firma.cif}) pentru {eticheta_luna(luna)}'
                + (f' — partea {i} din {nr}' if nr > 1 else '') + '.\n'
                + (f'{c.nr_fisiere} fișiere, organizate pe foldere, cu index în 00_Index.csv.\n' if i == 1
                   else 'Continuarea documentelor; indexul complet este în partea 1.\n'))
            if i == 1 and c.nr_lipsuri:
                corp += f'\nAtenție: {c.nr_lipsuri} documente încă lipsesc sau necesită atenție; lista este în 00_Lipsuri.txt.\n'
            corp += '\nMulțumesc.\n'
            msg = EmailMessage(subject=f'Documente contabile {firma.denumire} — {eticheta_luna(luna)}'
                                       + (f' ({i}/{nr})' if nr > 1 else ''),
                               body=corp, from_email=settings.DEFAULT_FROM_EMAIL, to=[catre])
            msg.attach(nume, continut, 'application/zip')
            msg.send(fail_silently=False)
    except Exception as exc:
        logger.exception('Trimitere dosar %s %s', firma.pk, luna)
        jurnal.eroare = f'{type(exc).__name__}: {exc}'[:1000]
        jurnal.save()
        return False, f'Trimiterea a eșuat: {jurnal.eroare}'
    jurnal.ok = True
    jurnal.save()
    return True, (f'Trimis la {catre} ({c.nr_fisiere} fișiere, {jurnal.dimensiune / 1048576:.1f} MB'
                  + (f', în {nr} e-mailuri' if nr > 1 else '') + ').')
