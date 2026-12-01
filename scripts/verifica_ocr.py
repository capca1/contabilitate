"""Verifică OCR-ul real (Tesseract) pe un bon și o factură generate; se rulează în containerul Docker:

    docker run --rm <imagine> python scripts/verifica_ocr.py
"""
import io
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from apps.dosar.services import extragere, ocr  # noqa: E402

BON = ['SC PRESTIGE SRL', 'CUI: RO 12345678', 'Str. Exemplu nr. 1, Arad', 'BON FISCAL Nr. 0001234', 'Data: 24.09.2026  Ora 14:32',
       'MOTORINA 25,12 L x 7,10      178,35', 'BENZINA 40,00 L x 6,41      256,40', '', 'TOTAL 434,75 RON', 'TVA 19%   69,41']
FACTURA = ['FACTURA FISCALA', 'Serie DLEC Nr. 0152', 'Data emiterii: 02.10.2026', 'Furnizor: DOBA LIVIA - EXPERT CONTABIL',
           'CUI: RO 15458395', 'IBAN: RO28BTRLRONCRT0CW5866701', 'Servicii contabilitate septembrie 2026   500,00',
           'Total fara TVA 500,00', 'Total de plata 500,00 RON']


def deseneaza(linii, latime=900, marime=34):
    font = ImageFont.load_default(size=marime)
    h = 60 + len(linii) * (marime + 18)
    img = Image.new('RGB', (latime, h), 'white')
    d = ImageDraw.Draw(img)
    for i, l in enumerate(linii):
        d.text((40, 30 + i * (marime + 18)), l, fill='black', font=font)
    return img


def jpeg(img, calitate=70) -> bytes:
    b = io.BytesIO()
    img.save(b, 'JPEG', quality=calitate)
    return b.getvalue()


def raport(titlu, continut, nume):
    d = extragere.extrage(continut, nume, cif_propriu='80808080')
    cheie = {k: d.get(k) for k in ('numar', 'data', 'suma', 'moneda', 'cui', 'iban', 'tip', 'ocr')}
    print(f'[{titlu}] {cheie}')
    return d


print('Tesseract disponibil:', ocr.disponibil())
raport('bon drept', jpeg(deseneaza(BON)), 'bon.jpg')
raport('bon rotit 90°', jpeg(deseneaza(BON).rotate(90, expand=True)), 'bon90.jpg')
raport('bon rezoluție mică', jpeg(deseneaza(BON, latime=520, marime=20), 55), 'mic.jpg')
raport('bon răsturnat 180°', jpeg(deseneaza(BON).rotate(180, expand=True)), 'bon180.jpg')
raport('factura drept', jpeg(deseneaza(FACTURA)), 'factura.jpg')

# scanare: PDF care conține doar o imagine
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.utils import ImageReader  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

buf = io.BytesIO()
c = canvas.Canvas(buf, pagesize=A4)
img = deseneaza(FACTURA, 1000, 38)
c.drawImage(ImageReader(img), 30, 400, width=535, height=535 * img.size[1] / img.size[0])
c.save()
raport('PDF scanat (doar imagine)', buf.getvalue(), 'scan.pdf')
