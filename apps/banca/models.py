"""Extrase bancare: conturi, importuri de fișiere, registrul unificat de tranzacții și potrivirile cu documente."""
from django.conf import settings
from django.db import models

from apps.firme.models import Firma


class ContBancar(models.Model):
    BANCI = [('revolut', 'Revolut Business'), ('ing', 'ING Business'), ('alta', 'Altă bancă')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='conturi_bancare')
    banca = models.CharField(max_length=10, choices=BANCI, default='alta')
    iban = models.CharField('IBAN', max_length=34)
    moneda = models.CharField(max_length=3, default='RON')
    denumire = models.CharField(max_length=100, blank=True, help_text='Ex. „Cont curent RON".')
    activ = models.BooleanField(default=True)
    profil_import = models.JSONField('Maparea coloanelor (salvată)', default=dict, blank=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['banca', 'iban']
        constraints = [models.UniqueConstraint(fields=['firma', 'iban'], name='uniq_cont_firma_iban')]
        verbose_name = 'Cont bancar'
        verbose_name_plural = 'Conturi bancare'

    def save(self, *args, **kwargs):
        self.iban = ''.join(self.iban.split()).upper()
        self.moneda = (self.moneda or 'RON').upper()
        super().save(*args, **kwargs)

    @property
    def iban_scurt(self) -> str:
        return f'…{self.iban[-4:]}' if len(self.iban) > 4 else self.iban

    def __str__(self):
        return f'{self.get_banca_display()} · {self.iban} ({self.moneda})'


class ImportExtras(models.Model):
    STARI = [('incarcat', 'Așteaptă maparea'), ('importat', 'Importat'), ('eroare', 'Eroare')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='importuri_extrase')
    cont = models.ForeignKey(ContBancar, null=True, blank=True, on_delete=models.SET_NULL, related_name='importuri')
    fisier = models.FileField(upload_to='banca/extrase/%Y/%m/')
    nume_original = models.CharField(max_length=255)
    hash_fisier = models.CharField(max_length=64, db_index=True)
    stare = models.CharField(max_length=10, choices=STARI, default='incarcat')
    data_start = models.DateField(null=True, blank=True)
    data_end = models.DateField(null=True, blank=True)
    nr_randuri = models.PositiveIntegerField(default=0)
    nr_noi = models.PositiveIntegerField(default=0)
    nr_duplicate = models.PositiveIntegerField(default=0)
    nr_sarite = models.PositiveIntegerField(default=0)
    eroare = models.TextField(blank=True)
    importat_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creat_la']
        verbose_name = 'Import extras'
        verbose_name_plural = 'Importuri extrase'

    def __str__(self):
        return self.nume_original


class TranzactiiQuerySet(models.QuerySet):
    def in_luna_contabila(self, luna):
        """Tranzacții ale lunii după data efectuării (sau a decontării, când efectuarea lipsește)."""
        import calendar
        interval = (luna, luna.replace(day=calendar.monthrange(luna.year, luna.month)[1]))
        return self.filter(models.Q(data_efectuarii__range=interval) |
                           models.Q(data_efectuarii__isnull=True, data__range=interval))


class TranzactieBancara(models.Model):
    STARI = [('nepotrivita', 'Fără document'), ('partiala', 'Parțial alocată'), ('potrivita', 'Potrivită'), ('asociat', 'Decontare persoană'), ('fara_document', 'Fără document (justificat)'),
             ('ignorata', 'Ignorată')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='tranzactii_bancare')
    cont = models.ForeignKey(ContBancar, on_delete=models.CASCADE, related_name='tranzactii')
    import_extras = models.ForeignKey(ImportExtras, null=True, blank=True, on_delete=models.SET_NULL, related_name='tranzactii')
    data = models.DateField(db_index=True, help_text='Data decontării (apare în extrasul băncii).')
    data_efectuarii = models.DateField(null=True, blank=True, db_index=True,
                                       help_text='Data efectuării plății (ex. cardul), dacă diferă de decontare.')
    suma = models.DecimalField(max_digits=16, decimal_places=2, help_text='Cu semn: plăți negative, încasări pozitive.')
    moneda = models.CharField(max_length=3, default='RON')
    descriere = models.TextField(blank=True)
    contrapartida = models.CharField(max_length=255, blank=True)
    iban_contrapartida = models.CharField(max_length=34, blank=True)
    cui_contrapartida = models.CharField(max_length=12, blank=True)
    referinta = models.CharField(max_length=255, blank=True)
    id_extern = models.CharField(max_length=100, blank=True)
    tip = models.CharField(max_length=60, blank=True)
    comision = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    sold = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    brut = models.JSONField(default=dict, blank=True)
    cheie_dedup = models.CharField(max_length=64)
    ordine = models.PositiveIntegerField(default=0, help_text='Ordinea cronologică în fișier (pentru tranzacții din aceeași zi).')
    stare = models.CharField(max_length=14, choices=STARI, default='nepotrivita', db_index=True)
    nota = models.CharField(max_length=255, blank=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    objects = TranzactiiQuerySet.as_manager()

    class Meta:
        ordering = ['-data', '-ordine', '-id']
        constraints = [models.UniqueConstraint(fields=['cont', 'cheie_dedup'], name='uniq_tranzactie_cont_cheie')]
        indexes = [models.Index(fields=['firma', 'data'])]
        verbose_name = 'Tranzacție bancară'
        verbose_name_plural = 'Tranzacții bancare'

    @property
    def incasare(self) -> bool:
        return self.suma > 0

    @property
    def data_contabila(self):
        """Data după care plata aparține lunii contabile: efectuarea, altfel decontarea."""
        return self.data_efectuarii or self.data

    @property
    def luna_diferita(self) -> bool:
        d = self.data_efectuarii
        return bool(d) and (d.year, d.month) != (self.data.year, self.data.month)

    @property
    def alocat(self):
        from decimal import Decimal
        return sum((p.suma or Decimal('0')) for p in self.potriviri.all() if p.confirmata)

    @property
    def nealocat(self):
        from decimal import Decimal
        return max(abs(self.suma) - self.alocat, Decimal('0'))

    @property
    def etichete_potrivire(self) -> list:
        """Documentele asociate (confirmate) sau, dacă nu există, ale primei propuneri/combinații."""
        toate = list(self.potriviri.all())
        conf = [p for p in toate if p.confirmata]
        if conf:
            return conf
        if not toate:
            return []
        prima = toate[0]
        return [p for p in toate if p.grup == prima.grup] if prima.grup else [prima]

    @property
    def text_cautare(self) -> str:
        return ' '.join(x for x in (self.descriere, self.contrapartida, self.referinta, self.iban_contrapartida) if x)

    def __str__(self):
        return f'{self.data:%d.%m.%Y} {self.suma} {self.moneda}'


class Potrivire(models.Model):
    """Legătura dintre o tranzacție și un document plătit/încasat. `confirmata=False` = doar propunere."""
    tranzactie = models.ForeignKey(TranzactieBancara, on_delete=models.CASCADE, related_name='potriviri')
    document_spv = models.ForeignKey('efactura.DocumentSPV', null=True, blank=True, on_delete=models.CASCADE, related_name='potriviri')
    factura = models.ForeignKey('facturare.Factura', null=True, blank=True, on_delete=models.CASCADE, related_name='potriviri')
    document_contabil = models.ForeignKey('dosar.DocumentContabil', null=True, blank=True, on_delete=models.CASCADE, related_name='potriviri')
    suma = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    scor = models.PositiveIntegerField(default=0)
    motiv = models.CharField(max_length=255, blank=True)
    confirmata = models.BooleanField(default=False)
    grup = models.CharField(max_length=36, blank=True, db_index=True,
                            help_text='Propunerile cu același grup (combinație de documente) se confirmă împreună.')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-confirmata', '-scor']
        verbose_name = 'Potrivire'
        verbose_name_plural = 'Potriviri'

    @property
    def document(self):
        return self.document_spv or self.factura or self.document_contabil

    @property
    def eticheta(self) -> str:
        if self.document_spv:
            d = self.document_spv
            return f'Factură primită {d.numar_factura or d.id_anaf} · {d.furnizor_nume or d.cif_emitent}'
        if self.factura:
            return f'Factură emisă {self.factura.numar_complet} · {self.factura.client.denumire}'
        if self.document_contabil:
            return f'{self.document_contabil.get_tip_display()} · {self.document_contabil}'
        return '—'


class RegulaBanca(models.Model):
    """Regulă de clasificare automată: tranzacțiile care conțin textul dat primesc starea și nota alese."""
    CAMPURI = [('contrapartida', 'Contraparte'), ('descriere', 'Descriere'), ('tip', 'Tip tranzacție'),
               ('iban', 'IBAN contraparte')]
    ACTIUNI = [('ignorata', 'Ignoră (nu are nevoie de document)'), ('fara_document', 'Justificat: nu există document')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='reguli_banca')
    camp = models.CharField(max_length=14, choices=CAMPURI, default='contrapartida')
    contine = models.CharField('Conține textul', max_length=120)
    actiune = models.CharField(max_length=14, choices=ACTIUNI, default='ignorata')
    nota = models.CharField(max_length=255, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['camp', 'contine']
        verbose_name = 'Regulă bancară'
        verbose_name_plural = 'Reguli bancare'

    def __str__(self):
        return f'{self.get_camp_display()} conține „{self.contine}" → {self.get_actiune_display()}'


class ExtrasPDF(models.Model):
    """PDF-ul oficial al băncii pentru un cont și o lună; intră în dosarul lunar alături de CSV-ul tranzacțiilor."""
    VERIFICARI = [('ok', 'Concordă cu CSV'), ('neconcordant', 'Nu concordă'), ('neverificat', 'Neverificat')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='extrase_pdf')
    cont = models.ForeignKey(ContBancar, on_delete=models.CASCADE, related_name='extrase_pdf')
    luna = models.DateField(db_index=True)
    fisier = models.FileField(upload_to='banca/extrase_pdf/%Y/%m/')
    nume_original = models.CharField(max_length=255)
    hash_fisier = models.CharField(max_length=64, db_index=True)
    perioada_start = models.DateField(null=True, blank=True)
    perioada_end = models.DateField(null=True, blank=True)
    sold_final = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    verificare = models.CharField(max_length=12, choices=VERIFICARI, default='neverificat')
    mesaj = models.CharField(max_length=500, blank=True)
    incarcat_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-luna', 'cont__iban', '-creat_la']
        verbose_name = 'Extras PDF'
        verbose_name_plural = 'Extrase PDF'

    def __str__(self):
        return f'{self.cont.iban_scurt} · {self.luna:%Y-%m}'
