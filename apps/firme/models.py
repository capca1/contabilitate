"""Multi-firmă: o `Firma` = un tenant (CUI). Utilizatorii au acces prin `AccesFirma`."""
import re

from django.conf import settings
from django.db import models

JUDETE = [
    ('RO-AB', 'Alba'), ('RO-AR', 'Arad'), ('RO-AG', 'Argeș'), ('RO-BC', 'Bacău'),
    ('RO-BH', 'Bihor'), ('RO-BN', 'Bistrița-Năsăud'), ('RO-BT', 'Botoșani'),
    ('RO-BV', 'Brașov'), ('RO-BR', 'Brăila'), ('RO-B', 'București'), ('RO-BZ', 'Buzău'),
    ('RO-CS', 'Caraș-Severin'), ('RO-CL', 'Călărași'), ('RO-CJ', 'Cluj'),
    ('RO-CT', 'Constanța'), ('RO-CV', 'Covasna'), ('RO-DB', 'Dâmbovița'),
    ('RO-DJ', 'Dolj'), ('RO-GL', 'Galați'), ('RO-GR', 'Giurgiu'), ('RO-GJ', 'Gorj'),
    ('RO-HR', 'Harghita'), ('RO-HD', 'Hunedoara'), ('RO-IL', 'Ialomița'),
    ('RO-IS', 'Iași'), ('RO-IF', 'Ilfov'), ('RO-MM', 'Maramureș'), ('RO-MH', 'Mehedinți'),
    ('RO-MS', 'Mureș'), ('RO-NT', 'Neamț'), ('RO-OT', 'Olt'), ('RO-PH', 'Prahova'),
    ('RO-SM', 'Satu Mare'), ('RO-SJ', 'Sălaj'), ('RO-SB', 'Sibiu'), ('RO-SV', 'Suceava'),
    ('RO-TR', 'Teleorman'), ('RO-TM', 'Timiș'), ('RO-TL', 'Tulcea'), ('RO-VS', 'Vaslui'),
    ('RO-VL', 'Vâlcea'), ('RO-VN', 'Vrancea'),
]


def normalize_cif(raw) -> str:
    """Scoate prefixul RO și orice non-cifră."""
    return re.sub(r'\D', '', str(raw or ''))


class Firma(models.Model):
    denumire = models.CharField(max_length=255)
    cif = models.CharField('CUI (fără RO)', max_length=12, unique=True)
    platitor_tva = models.BooleanField('Plătitor de TVA', default=True)
    reg_com = models.CharField('Nr. Reg. Com.', max_length=30, blank=True)
    adresa = models.CharField('Stradă, număr', max_length=255)
    oras = models.CharField('Localitate', max_length=100,
                            help_text='București: SECTOR1…SECTOR6')
    judet = models.CharField(max_length=6, choices=JUDETE)
    cod_postal = models.CharField(max_length=10, blank=True)
    iban = models.CharField(max_length=34, blank=True)
    banca = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    telefon = models.CharField(max_length=30, blank=True)
    capital_social = models.CharField(max_length=20, blank=True)
    intocmit_de = models.CharField('Întocmit de (pe factură)', max_length=100, blank=True)
    intocmit_cnp = models.CharField('CNP întocmitor (pe factură)', max_length=13, blank=True)
    email_contabil = models.EmailField('E-mail contabil', blank=True,
                                       help_text='Destinatarul dosarului lunar de documente.')
    dosar_trimitere_automata = models.BooleanField(
        'Trimite automat dosarul lunar când e complet', default=False)
    MEDII_ANAF = [('test', 'Test (facturile nu au efect fiscal)'), ('prod', 'Producție')]
    mediu_anaf = models.CharField('Mediu e-Factura pentru emitere', max_length=4, choices=MEDII_ANAF,
                                  default='test')
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['denumire']
        verbose_name = 'Firmă'
        verbose_name_plural = 'Firme'

    def save(self, *args, **kwargs):
        self.cif = normalize_cif(self.cif)
        super().save(*args, **kwargs)

    @property
    def cif_tva(self) -> str:
        return f'RO{self.cif}' if self.platitor_tva else self.cif

    def __str__(self):
        return f'{self.denumire} ({self.cif_tva})'


class AccesFirma(models.Model):
    ROLURI = [('admin', 'Administrator'), ('operator', 'Operator'), ('citire', 'Doar citire')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='accese_firme')
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='accese')
    rol = models.CharField(max_length=10, choices=ROLURI, default='operator')

    class Meta:
        unique_together = [('user', 'firma')]
        verbose_name = 'Acces firmă'
        verbose_name_plural = 'Accese firme'

    def __str__(self):
        return f'{self.user} → {self.firma} ({self.rol})'


def firme_pentru(user):
    """Firmele la care utilizatorul are acces (superuserul le vede pe toate)."""
    if user.is_superuser:
        return Firma.objects.filter(activa=True)
    return Firma.objects.filter(activa=True, accese__user=user)
