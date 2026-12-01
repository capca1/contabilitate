"""OCR pentru documente scanate sau fotografiate (generate de mașină, nu scrise de mână) cu Tesseract.

- imagini (JPG/PNG/WEBP): îndreptare după EXIF, tonuri de gri, mărire dacă e mică, contrast, orientare automată (OSD);
- PDF fără strat de text (scanări): paginile se randează cu pypdfium2 și se citesc ca imagini.
Tesseract rulează ca proces extern (în imaginea Docker); fără el (ex. dezvoltare pe Windows) `disponibil()` e False
și documentele rămân „incomplete", completabile manual.
"""
from __future__ import annotations

import io
import logging
import shutil

from django.conf import settings

logger = logging.getLogger(__name__)
LIMITA_PAGINI = 4
LATURA_MAXIMA = 2800
LATURA_MINIMA = 1500


def disponibil() -> bool:
    if not getattr(settings, 'OCR_ENABLED', True):
        return False
    return shutil.which('tesseract') is not None


def _limba() -> str:
    return getattr(settings, 'OCR_LANG', 'ron+eng')


def _pregateste(img):
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(img).convert('L')
    w, h = img.size
    if max(w, h) > LATURA_MAXIMA:
        f = LATURA_MAXIMA / max(w, h)
        img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    elif max(w, h) < LATURA_MINIMA:
        f = LATURA_MINIMA / max(w, h)
        img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    return ImageOps.autocontrast(img)


def _roteste_dupa_osd(img):
    """Corectează orientarea (poze făcute pe orizontală / răsturnate). Orice eroare lasă imaginea neschimbată."""
    try:
        import pytesseract
        osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT, timeout=20)
        unghi = int(osd.get('rotate') or 0)
        if unghi and float(osd.get('orientation_conf') or 0) >= 2:
            return img.rotate(-unghi, expand=True)
    except Exception:
        pass
    return img


def _citeste(img) -> str:
    import pytesseract
    timeout = int(getattr(settings, 'OCR_TIMEOUT', 45))
    img = _roteste_dupa_osd(_pregateste(img))
    text = pytesseract.image_to_string(img, lang=_limba(), config='--psm 6', timeout=timeout)
    if len(text.strip()) < 25:                       # aspect neregulat: încearcă segmentarea automată pe coloane
        text = pytesseract.image_to_string(img, lang=_limba(), config='--psm 4', timeout=timeout)
    return text


def text_din_imagine(continut: bytes) -> str:
    """Textul recunoscut dintr-o poză/scanare. Gol la orice eroare (fișier corupt, Tesseract lipsă, timeout)."""
    if not disponibil():
        return ''
    try:
        from PIL import Image
        return _citeste(Image.open(io.BytesIO(continut)))
    except Exception:
        logger.exception('OCR imagine eșuat')
        return ''


def text_din_pdf_scanat(continut: bytes) -> str:
    """Text OCR din primele pagini ale unui PDF care nu are strat de text."""
    if not disponibil():
        return ''
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(continut)
        pagini = []
        for i in range(min(len(pdf), LIMITA_PAGINI)):
            pagini.append(_citeste(pdf[i].render(scale=2.3).to_pil()))
        return '\n'.join(pagini)
    except Exception:
        logger.exception('OCR PDF eșuat')
        return ''
