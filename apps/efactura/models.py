"""Seiful de token-uri ANAF — model preluat din pkptooldjango, legat de `Firma`.

Un certificat calificat (semnătură electronică) se autorizează o singură dată în
browser (OAuth 2.0 Authorization Code); ANAF întoarce access (90 zile) + refresh
(365 zile) JWT. Un token acoperă mai multe firme (`AnafTokenFirma`), fiecare firmă
din aplicație având drept SPV pentru certificatul respectiv.
"""
from datetime import timedelta
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.firme.models import Firma

from .crypto import EncryptedTextField

REFRESH_INAINTE_ZILE = 7
REAUTORIZARE_AVERTIZARE_ZILE = 30


class AnafOAuthApp(models.Model):
    """Aplicația OAuth înregistrată în portalul ANAF (un client_id pentru toate firmele)."""
    MEDII = [('test', 'Test'), ('prod', 'Producție')]

    nume = models.CharField(max_length=100)
    mediu = models.CharField(max_length=10, choices=MEDII, default='test')
    client_id = models.CharField(max_length=255)
    client_secret = EncryptedTextField(blank=True)
    redirect_uri = models.CharField(
        max_length=300, help_text='Identic cu cel înregistrat la ANAF (https).')
    activ = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Aplicație OAuth ANAF'
        verbose_name_plural = 'Aplicații OAuth ANAF'

    def __str__(self):
        return f'{self.nume} ({self.get_mediu_display()})'


class AnafToken(models.Model):
    STARI = [
        ('activ', 'Activ'),
        ('refresh_necesar', 'Refresh necesar'),
        ('reautorizare_necesara', 'Reautorizare necesară'),
        ('revocat', 'Revocat'),
    ]

    oauth_app = models.ForeignKey(AnafOAuthApp, on_delete=models.PROTECT, related_name='tokens')
    serial_certificat = models.CharField(max_length=255, blank=True)
    access_token = EncryptedTextField(blank=True)
    refresh_token = EncryptedTextField(blank=True)
    access_expira_la = models.DateTimeField(null=True, blank=True)
    refresh_expira_la = models.DateTimeField(null=True, blank=True)
    stare = models.CharField(max_length=30, choices=STARI, default='activ')
    ultima_reimprospatare = models.DateTimeField(null=True, blank=True)
    creat_la = models.DateTimeField(auto_now_add=True)
    actualizat_la = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Token ANAF'
        verbose_name_plural = 'Token-uri ANAF'
        constraints = [models.UniqueConstraint(
            fields=['oauth_app', 'serial_certificat'], name='uniq_oauth_app_serial')]

    def __str__(self):
        return f'Token {self.serial_certificat or "?"}'

    def access_valid(self) -> bool:
        return bool(self.access_token) and self.access_expira_la is not None \
            and self.access_expira_la > timezone.now()

    def refresh_valid(self) -> bool:
        return bool(self.refresh_token) and self.refresh_expira_la is not None \
            and self.refresh_expira_la > timezone.now()

    def needs_refresh(self, inainte_zile: int = REFRESH_INAINTE_ZILE) -> bool:
        if not self.refresh_valid():
            return False
        if self.access_expira_la is None:
            return True
        return self.access_expira_la <= timezone.now() + timedelta(days=inainte_zile)

    def zile_pana_la_reautorizare(self):
        if self.refresh_expira_la is None:
            return None
        return (self.refresh_expira_la - timezone.now()).days

    @property
    def badge(self) -> tuple[str, str]:
        if self.stare == 'revocat':
            return ('neutral', 'Revocat')
        if self.stare == 'reautorizare_necesara' or not self.refresh_valid():
            return ('danger', 'Reautorizare necesară')
        if self.access_valid():
            return ('success', 'Valid')
        return ('warning', 'Refresh necesar')

    @property
    def avertizare_reautorizare(self):
        z = self.zile_pana_la_reautorizare()
        if z is None:
            return None
        if z < 0:
            return ('danger', 'Reautorizare EXPIRATĂ')
        if z <= REAUTORIZARE_AVERTIZARE_ZILE:
            return ('warning', f'Reautorizare în {z} zile')
        return None


class AnafTokenFirma(models.Model):
    """O firmă acoperită de un token/certificat + verificarea accesului SPV real."""
    STARI_ACCES = [
        ('necunoscut', 'Neverificat'),
        ('ok', 'Acces confirmat'),
        ('refuzat', 'Fără drept SPV'),
        ('eroare', 'Eroare verificare'),
    ]

    token = models.ForeignKey(AnafToken, on_delete=models.CASCADE, related_name='firme')
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='tokene_anaf')
    stare_acces = models.CharField(max_length=20, choices=STARI_ACCES, default='necunoscut')
    verificat_la = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['token', 'firma'], name='uniq_token_firma')]

    @property
    def badge_acces(self) -> tuple[str, str]:
        return {
            'ok': ('success', 'Acces OK'),
            'refuzat': ('danger', 'Fără drept SPV'),
            'eroare': ('warning', 'Eroare verificare'),
        }.get(self.stare_acces, ('neutral', 'Neverificat'))


class AnafCallLog(models.Model):
    """Jurnal apeluri către ANAF (audit). Fără token în clar."""
    token = models.ForeignKey(AnafToken, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name='call_logs')
    endpoint = models.CharField(max_length=255)
    cif = models.CharField(max_length=20, blank=True)
    http_status = models.IntegerField(null=True, blank=True)
    ok = models.BooleanField(default=False)
    mesaj = models.TextField(blank=True)
    durata_ms = models.IntegerField(null=True, blank=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creat_la']
        verbose_name = 'Jurnal apel ANAF'
        verbose_name_plural = 'Jurnal apeluri ANAF'

    def __str__(self):
        return f'{self.endpoint} → {self.http_status}'


class DocumentSPV(models.Model):
    """Document din SPV/e-Factura: factură primită de la furnizori, factură trimisă, erori.

    Lista vine de la ANAF (`listaMesajeFactura`, doar ultimele 60 de zile); ZIP-ul semnat de
    Ministerul Finanțelor (arhiva legală) se descarcă și se parsează local. Idempotent pe `id_anaf`.
    """
    STARI = [('nou', 'Nedescărcat'), ('parsat', 'Descărcat'), ('eroare', 'Eroare')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='documente_spv')
    id_anaf = models.CharField('ID descărcare ANAF', max_length=32, unique=True)
    id_solicitare = models.CharField(max_length=32, blank=True)
    tip = models.CharField(max_length=40, blank=True)
    data_creare = models.DateTimeField(null=True, blank=True, db_index=True)
    detalii = models.TextField(blank=True)
    cif_emitent = models.CharField(max_length=20, blank=True)
    cif_beneficiar = models.CharField(max_length=20, blank=True)

    stare = models.CharField(max_length=10, choices=STARI, default='nou')
    zip_arhiva = models.FileField(upload_to='efactura/spv/%Y/%m/', blank=True)
    pdf_fisier = models.FileField(upload_to='efactura/spv_pdf/%Y/%m/', blank=True)
    descarcat_la = models.DateTimeField(null=True, blank=True)
    eroare = models.TextField(blank=True)

    numar_factura = models.CharField(max_length=64, blank=True)
    data_emitere = models.DateField(null=True, blank=True)
    data_scadenta = models.DateField(null=True, blank=True)
    moneda = models.CharField(max_length=3, blank=True)
    furnizor_cif = models.CharField(max_length=20, blank=True)
    furnizor_nume = models.CharField(max_length=255, blank=True)
    beneficiar_cif = models.CharField(max_length=20, blank=True)
    beneficiar_nume = models.CharField(max_length=255, blank=True)
    valoare_fara_tva = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valoare_tva = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valoare_totala = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    # date de plată (din XML)
    iban_furnizor = models.CharField('IBAN furnizor', max_length=34, blank=True)
    titular_cont = models.CharField(max_length=255, blank=True)
    referinta_plata = models.CharField(max_length=140, blank=True)
    mod_plata = models.CharField(max_length=60, blank=True)
    platita_la = models.DateField('Plătită la', null=True, blank=True)

    creat_la = models.DateTimeField(auto_now_add=True)
    actualizat_la = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_creare', '-id']
        indexes = [models.Index(fields=['firma', 'data_creare'])]
        verbose_name = 'Document SPV'
        verbose_name_plural = 'Documente SPV'

    def __str__(self):
        return f'{self.tip or "mesaj"} {self.numar_factura or self.id_anaf}'

    @property
    def e_factura(self) -> bool:
        t = (self.tip or '').upper()
        return 'FACTURA' in t and 'ERORI' not in t

    @property
    def platit(self):
        from decimal import Decimal
        from django.db.models import Sum
        return self.potriviri.filter(confirmata=True).aggregate(s=Sum('suma'))['s'] or Decimal('0')

    @property
    def restant(self):
        from decimal import Decimal
        return max(abs(self.valoare_totala or Decimal('0')) - self.platit, Decimal('0'))

    @property
    def stare_plata(self) -> tuple[str, str]:
        """(clasă chip, text): Plătită / scadent în N zile / depășit cu N zile / fără scadență."""
        import datetime as dt
        if self.platita_la:
            return ('ok', f'Plătită {self.platita_la:%d.%m.%Y}')
        if self.platit > 0:
            return ('warn', f'Plătit parțial: {self.platit} din {abs(self.valoare_totala or 0)}')
        if not self.data_scadenta:
            return ('mute', 'Fără scadență')
        zile = (self.data_scadenta - dt.date.today()).days
        if zile < 0:
            return ('bad', f'Depășit cu {-zile} zile')
        if zile == 0:
            return ('warn', 'Scadent azi')
        return ('warn' if zile <= 7 else 'info', f'Scadent în {zile} zile')

    @property
    def primita(self) -> bool:
        return 'PRIMITA' in (self.tip or '').upper()

    @property
    def trimisa(self) -> bool:
        return 'TRIMISA' in (self.tip or '').upper()


class TokenAgentSPV(models.Model):
    """Token de autentificare pentru agentul local Windows care accesează SPVWS2 cu stick-ul USB."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='agenti_spv')
    nume = models.CharField(max_length=100, default='PC Windows')
    token = models.CharField(max_length=80, unique=True, db_index=True)
    activ = models.BooleanField(default=True)
    ultima_activitate = models.DateTimeField(null=True, blank=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creat_la']
        verbose_name = 'Token Agent SPV'
        verbose_name_plural = 'Token-uri Agent SPV'

    @classmethod
    def genereaza_token(cls) -> str:
        return secrets.token_urlsafe(32)

    def __str__(self):
        return f'{self.user} — {self.nume}'


class CerereSPVFiscal(models.Model):
    """Cerere pusă în coadă din aplicația web pentru agentul local (SPVWS2 mTLS)."""
    TIPURI = [
        ('sync_mesaje', 'Sincronizare mesaje și documente SPV (ultimele zile)'),
        ('Situatie Sintetica', 'Fișa pe plătitor (Situație sintetică / ROL)'),
        ('Obligatii de plata', 'Situația obligațiilor de plată'),
        ('Nota obligatiilor de plata', 'Nota obligațiilor de plată'),
        ('VECTOR FISCAL', 'Vector fiscal'),
        ('Istoric bilant', 'Istoric bilanțuri depuse'),
        ('DATE IDENTIFICARE', 'Date de identificare'),
    ]
    STARI = [
        ('asteapta_agent', 'Așteaptă agentul local'),
        ('trimisa', 'Trimisă la ANAF (așteaptă generarea PDF)'),
        ('finalizata', 'Finalizată'),
        ('eroare', 'Eroare'),
    ]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='cereri_spv_fiscale')
    tip = models.CharField(max_length=40, choices=TIPURI, default='sync_mesaje')
    zile = models.PositiveSmallIntegerField(default=60)
    stare = models.CharField(max_length=20, choices=STARI, default='asteapta_agent', db_index=True)
    id_solicitare = models.CharField(max_length=64, blank=True, db_index=True)
    mesaj = models.TextField(blank=True)
    creat_de = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    creat_la = models.DateTimeField(auto_now_add=True)
    actualizat_la = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-creat_la']
        verbose_name = 'Cerere SPV fiscală'
        verbose_name_plural = 'Cereri SPV fiscale'

    def __str__(self):
        return f'{self.firma.cif} · {self.get_tip_display()} ({self.stare})'


class MesajSPVFiscal(models.Model):
    """Mesaj / document descărcat din SPVWS2 (Fișe ROL, Recipise, Decizii, Certificate, Vector fiscal)."""
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='mesaje_spv_fiscale')
    id_mesaj = models.CharField(max_length=64, db_index=True)
    id_solicitare = models.CharField(max_length=64, blank=True, db_index=True)
    tip = models.CharField(max_length=80, blank=True, db_index=True)
    cif = models.CharField(max_length=20, blank=True)
    data_creare = models.DateTimeField(null=True, blank=True, db_index=True)
    data_creare_text = models.CharField(max_length=40, blank=True)
    detalii = models.TextField(blank=True)
    fisier = models.FileField(upload_to='efactura/spv_fiscale/%Y/%m/', blank=True)
    nume_fisier = models.CharField(max_length=255, blank=True)
    serial_certificat = models.CharField(max_length=120, blank=True)
    document_dosar = models.ForeignKey(
        'dosar.DocumentContabil', null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data_creare', '-id']
        constraints = [
            models.UniqueConstraint(fields=['firma', 'id_mesaj'], name='uniq_firma_mesaj_spv_fiscal')
        ]
        verbose_name = 'Mesaj / Document SPV'
        verbose_name_plural = 'Mesaje & Documente SPV'

    @property
    def is_pdf(self) -> bool:
        n = (self.nume_fisier or (self.fisier.name if self.fisier else '')).lower()
        return n.endswith('.pdf')

    def __str__(self):
        return f'{self.tip or "Document SPV"} #{self.id_mesaj}'

