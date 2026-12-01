"""Măsoară durata OCR pe imagini de dimensiuni realiste (poze de telefon). Rulează în container:

    docker exec <container> python scripts/masoara_ocr.py
"""
import io
import os
import random
import sys
import time

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

from apps.dosar.services import extragere, ocr  # noqa: E402

BON = ['SC PRESTIGE SRL', 'CUI: RO 12345678', 'Str. Exemplu nr. 1, Arad', 'BON FISCAL Nr. 0001234', 'Data: 24.09.2026  Ora 14:32',
       'MOTORINA 25,12 L x 7,10      178,35', 'BENZINA 40,00 L x 6,41      256,40', 'TOTAL 434,75 RON', 'TVA 19%   69,41']


def poza(latura_mare=4000, zgomot=True):
    """Bon tipărit ocupând o parte dintr-o poză mare, cu zgomot și ușor neclară (ca o poză de telefon)."""
    w, h = int(latura_mare * 0.75), latura_mare
    img = Image.new('RGB', (w, h), (205, 200, 190))
    d = ImageDraw.Draw(img)
    marime = int(latura_mare / 60)
    font = ImageFont.load_default(size=marime)
    x0, y0 = int(w * 0.18), int(h * 0.12)
    d.rectangle([x0 - 40, y0 - 40, w - x0, y0 + len(BON) * (marime + 30) + 40], fill=(250, 250, 248))
    for i, l in enumerate(BON):
        d.text((x0, y0 + i * (marime + 30)), l, fill=(25, 25, 25), font=font)
    if zgomot:
        px = img.load()
        for _ in range(w * h // 40):
            x, y = random.randrange(w), random.randrange(h)
            v = random.randint(-30, 30)
            r, g, b = px[x, y]
            px[x, y] = (max(0, min(255, r + v)), max(0, min(255, g + v)), max(0, min(255, b + v)))
        img = img.filter(ImageFilter.GaussianBlur(1.2))
    return img


def jpeg(img):
    b = io.BytesIO()
    img.save(b, 'JPEG', quality=85)
    return b.getvalue()


print('Tesseract:', ocr.disponibil(), '| OMP_THREAD_LIMIT =', os.environ.get('OMP_THREAD_LIMIT'))
for nume, latura, rot in [('12 MP (4000 px)', 4000, 0), ('12 MP rotită 90°', 4000, 90), ('8 MP (3264 px)', 3264, 0), ('2 MP (1600 px)', 1600, 0)]:
    img = poza(latura)
    if rot:
        img = img.rotate(rot, expand=True)
    continut = jpeg(img)
    t0 = time.monotonic()
    d = extragere.extrage(continut, 'poza.jpg', cif_propriu='80808080')
    t = time.monotonic() - t0
    print(f'{nume:20s} fișier {len(continut) / 1e6:4.1f} MB  OCR {t:5.1f} s  -> suma={d.get("suma")} data={d.get("data")} cui={d.get("cui")}')
