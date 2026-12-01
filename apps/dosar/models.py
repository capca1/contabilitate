"""Dosarul contabil lunar: documente încărcate, reguli recurente, justificări, istoricul trimiterilor."""
import os

from django.conf import settings
from django.db import models

from apps.firme.models import Firma


class DocumentContabil(models.Model):
    TIPURI = [
        ('extras', 'Extras de cont'),
        ('factura_primita', 'Factură primită (în afara e-Factura)'),
        ('chitanta', 'Chitanță / bon fiscal'),
        ('contract', 'Contract'),
        ('stat_plata', 'Stat de plată / salarii'),
        ('taxe', 'Taxe și impozite'),
        ('alt', 'Alt document'),
    ]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='documente_contabile')
    luna = models.DateField(help_text='Prima zi a lunii căreia îi aparține documentul.', db_index=True)
    tip = models.CharField(max_length=20, choices=TIPURI, default='alt')
    fisier = models.FileField(upload_to='dosar/%Y/%m/')
    nume_original = models.CharField(max_length=255, blank=True)
    descriere = models.CharField(max_length=255, blank=True)
    partener = models.CharField('Partener (furnizor/client)', max_length=255, blank=True)
    suma = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    data_document = models.DateField(null=True, blank=True)
    numar = models.CharField('Număr document', max_length=60, blank=True)
    moneda = models.CharField(max_length=3, default='RON')
    cui_partener = models.CharField('CUI partener', max_length=12, blank=True)
    directie = models.CharField(max_length=6, default='primit', choices=[('primit', 'Primit (cheltuială)'), ('emis', 'Emis (încasare)')])
    sursa = models.CharField(max_length=12, blank=True, help_text='incarcare / tranzactie')
    hash_fisier = models.CharField(max_length=64, blank=True, db_index=True)
    citit_ocr = models.BooleanField(default=False, help_text='Datele au fost citite prin OCR: se verifică.')
    procesare = models.CharField(max_length=8, default='gata', db_index=True,
                                 choices=[('gata', 'Gata'), ('coada', 'În așteptare'), ('in_curs', 'Se citește'), ('eroare', 'Eroare')],
                                 help_text='Citirea documentului (OCR, partener din ANAF) rulează în fundal.')
    eroare_procesare = models.CharField(max_length=255, blank=True)
    text_ocr = models.TextField(blank=True)
    incarcat_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name='+')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['luna', 'tip', 'creat_la']
        verbose_name = 'Document contabil'
        verbose_name_plural = 'Documente contabile'

    @property
    def incomplet(self) -> bool:
        return self.suma is None or self.data_document is None

    def __str__(self):
        return self.nume_original or os.path.basename(self.fisier.name)


class Recurenta(models.Model):
    """Document așteptat în fiecare lună (abonament, chirie, contabil...). Lipsa lui devine alertă."""
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='recurente')
    partener = models.CharField(max_length=255, help_text='Numele furnizorului, așa cum apare pe factură.')
    cif = models.CharField('CUI furnizor', max_length=12, blank=True,
                           help_text='Dacă e completat, potrivirea cu facturile din e-Factura se face pe CUI.')
    descriere = models.CharField(max_length=255, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['partener']
        verbose_name = 'Document recurent'
        verbose_name_plural = 'Documente recurente'

    def __str__(self):
        return self.partener


class Justificare(models.Model):
    """O lipsă declarată justificată („nu există document", „n/a") — dispare din lista de lipsuri."""
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='justificari')
    luna = models.DateField(db_index=True)
    cheie = models.CharField(max_length=60)
    motiv = models.CharField(max_length=255)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['firma', 'luna', 'cheie'], name='uniq_justificare')]


def _cale_pachet(instance, nume):
    return f'arhiva_dosare/{instance.firma.cif}/{instance.luna:%Y-%m}/{nume}'


class PachetDosar(models.Model):
    """Copie păstrată pe server a pachetului lunar generat/trimis (grupat pe firmă și lună)."""
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='pachete_dosar')
    luna = models.DateField(db_index=True)
    nume = models.CharField(max_length=255)
    fisier = models.FileField(upload_to=_cale_pachet, max_length=300)
    nr_fisiere = models.PositiveIntegerField(default=0)
    dimensiune = models.PositiveIntegerField(default=0, help_text='octeți')
    nr_lipsuri = models.PositiveIntegerField(default=0)
    sursa = models.CharField(max_length=12, default='descarcare', help_text='trimitere / descarcare')
    creat_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creat_la']
        verbose_name = 'Pachet dosar arhivat'
        verbose_name_plural = 'Pachete dosar arhivate'


class TrimitereDosar(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='trimiteri_dosar')
    luna = models.DateField(db_index=True)
    catre = models.CharField(max_length=255)
    nr_fisiere = models.PositiveIntegerField(default=0)
    dimensiune = models.PositiveIntegerField(default=0, help_text='octeți')
    nr_lipsuri = models.PositiveIntegerField(default=0)
    ok = models.BooleanField(default=False)
    automat = models.BooleanField(default=False, help_text='Trimis de planificatorul zilnic.')
    eroare = models.TextField(blank=True)
    trimis_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name='+')
    trimis_la = models.DateTimeField(auto_now_add=True)
    pachet = models.ForeignKey(PachetDosar, null=True, blank=True, on_delete=models.SET_NULL, related_name='trimiteri')

    class Meta:
        ordering = ['-trimis_la']
        verbose_name = 'Trimitere dosar'
        verbose_name_plural = 'Trimiteri dosar'


class RulareJob(models.Model):
    """Marcaj „jobul zilnic a rulat azi" — evită rularea dublă între procese."""
    nume = models.CharField(max_length=30, unique=True)
    ultima_zi = models.DateField(null=True, blank=True)
