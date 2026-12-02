from decimal import ROUND_HALF_UP, Decimal

from django.db import models, transaction
from django.utils import timezone

from apps.firme.models import JUDETE, Firma, normalize_cif

D2 = Decimal('0.01')


def r2(x) -> Decimal:
    return Decimal(x).quantize(D2, rounding=ROUND_HALF_UP)


class Client(models.Model):
    TIPURI = [('juridica', 'Persoană juridică'), ('fizica', 'Persoană fizică (B2C)')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='clienti')
    tip = models.CharField(max_length=10, choices=TIPURI, default='juridica')
    denumire = models.CharField(max_length=255)
    cif = models.CharField('CUI / CNP', max_length=15, blank=True)
    platitor_tva = models.BooleanField('Plătitor de TVA', default=True)
    reg_com = models.CharField(max_length=30, blank=True)
    adresa = models.CharField(max_length=255)
    oras = models.CharField(max_length=100, help_text='București: SECTOR1…SECTOR6')
    judet = models.CharField(max_length=6, choices=JUDETE)
    tara = models.CharField(max_length=2, default='RO')
    email = models.EmailField(blank=True)
    telefon = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ['denumire']

    def save(self, *args, **kwargs):
        if self.tip == 'juridica':
            self.cif = normalize_cif(self.cif)
        super().save(*args, **kwargs)

    @property
    def cif_tva(self) -> str:
        return f'RO{self.cif}' if self.platitor_tva and self.tip == 'juridica' and self.cif else self.cif

    def __str__(self):
        return f'{self.denumire} ({self.cif})' if self.cif else self.denumire


class SerieFactura(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='serii')
    serie = models.CharField(max_length=10)
    urmatorul_numar = models.PositiveIntegerField(default=1)
    implicita = models.BooleanField(default=False)

    class Meta:
        unique_together = [('firma', 'serie')]
        ordering = ['serie']

    def __str__(self):
        return self.serie


class Factura(models.Model):
    TIPURI = [('380', 'Factură'), ('381', 'Notă de credit (storno)')]
    STARI_ANAF = [
        ('netrimisa', 'Netrimisă'),
        ('in_prelucrare', 'În prelucrare'),
        ('ok', 'Validată ANAF'),
        ('nok', 'Respinsă ANAF'),
        ('eroare', 'Eroare transmitere'),
    ]
    MONEDE = [('RON', 'RON'), ('EUR', 'EUR'), ('USD', 'USD')]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='facturi')
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name='facturi')
    tip = models.CharField(max_length=3, choices=TIPURI, default='380')
    serie = models.ForeignKey(SerieFactura, on_delete=models.PROTECT, related_name='facturi')
    numar = models.PositiveIntegerField(null=True, blank=True, editable=False)
    data_emitere = models.DateField(default=timezone.localdate)
    data_scadenta = models.DateField(null=True, blank=True)
    moneda = models.CharField(max_length=3, choices=MONEDE, default='RON')
    observatii = models.TextField(blank=True)
    factura_origine = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.PROTECT, related_name='storno',
        help_text='Pentru nota de credit: factura corectată.')
    contract = models.ForeignKey(
        'contracte.Contract', null=True, blank=True, on_delete=models.SET_NULL, related_name='facturi',
        help_text='Contractul în baza căruia a fost emisă factura.')

    # Totaluri (denormalizate la emitere)
    total_fara_tva = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_tva = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    emisa = models.BooleanField(default=False, help_text='Număr alocat; nu mai poate fi modificată.')

    # e-Factura
    stare_anaf = models.CharField(max_length=15, choices=STARI_ANAF, default='netrimisa')
    incasata_la = models.DateField(null=True, blank=True, help_text='Data încasării (din extrasul bancar).')
    mediu_trimitere = models.CharField(max_length=4, blank=True,
                                       help_text='Mediul ANAF în care a fost trimisă (test/prod).')
    id_incarcare = models.CharField(max_length=32, blank=True)
    id_descarcare = models.CharField(max_length=32, blank=True)
    trimisa_la = models.DateTimeField(null=True, blank=True)
    verificata_la = models.DateTimeField(null=True, blank=True)
    erori_anaf = models.TextField(blank=True)
    xml_trimis = models.FileField(upload_to='efactura/xml/%Y/%m/', blank=True)
    zip_raspuns = models.FileField(upload_to='efactura/zip/%Y/%m/', blank=True)
    pdf_fisier = models.FileField(upload_to='facturi/pdf/%Y/%m/', blank=True)

    creat_la = models.DateTimeField(auto_now_add=True)
    actualizat_la = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_emitere', '-id']
        constraints = [models.UniqueConstraint(
            fields=['serie', 'numar'], name='uniq_serie_numar', condition=models.Q(numar__isnull=False))]

    @property
    def numar_complet(self) -> str:
        if self.numar is None:
            return 'ciornă'
        return f'{self.serie.serie}{self.numar:04d}'       # exact ca în ANAF: CAP0621

    @property
    def numar_afisat(self) -> str:
        """Pe PDF numărul se afișează cu spațiu (CAP 0621); în ANAF/XML rămâne CAP0621."""
        if self.numar is None:
            return 'ciornă'
        return f'{self.serie.serie} {self.numar:04d}'

    @property
    def cod_fisier(self) -> str:
        """Număr fără spații, sigur pentru nume de fișier."""
        return self.numar_complet

    def __str__(self):
        return f'{self.numar_complet} — {self.client.denumire}'

    @property
    def editabila(self) -> bool:
        return not self.emisa

    @property
    def retrimitere_posibila(self) -> bool:
        return self.emisa and self.stare_anaf in ('netrimisa', 'nok', 'eroare')

    def linii_ordonate(self):
        return self.linii.all().order_by('pk')

    def calculeaza(self):
        """Totaluri + defalcare TVA pe cote. Rotunjire pe linie, TVA pe baza cotei."""
        baze: dict[Decimal, Decimal] = {}
        for l in self.linii_ordonate():
            baze[l.cota_tva] = baze.get(l.cota_tva, Decimal('0')) + l.valoare_neta
        defalcare = []
        total_baza = total_tva = Decimal('0')
        for cota in sorted(baze):
            baza = baze[cota]
            tva = r2(baza * cota / 100)
            defalcare.append({'cota': cota, 'baza': baza, 'tva': tva})
            total_baza += baza
            total_tva += tva
        return {'defalcare': defalcare, 'fara_tva': total_baza, 'tva': total_tva,
                'total': total_baza + total_tva}

    @transaction.atomic
    def emite(self):
        """Alocă numărul (atomic, fără goluri) și îngheață factura."""
        if self.emisa:
            return
        if not self.linii.exists():
            raise ValueError('Factura nu are nicio linie.')
        serie = SerieFactura.objects.select_for_update().get(pk=self.serie_id)
        self.numar = serie.urmatorul_numar
        serie.urmatorul_numar += 1
        serie.save(update_fields=['urmatorul_numar'])
        c = self.calculeaza()
        self.total_fara_tva, self.total_tva, self.total = c['fara_tva'], c['tva'], c['total']
        self.emisa = True
        self.save()
        self.genereaza_pdf()

    def genereaza_pdf(self):
        """Generează și stochează PDF-ul; o eroare de randare nu blochează emiterea."""
        import logging

        from .services import pdf
        try:
            pdf.salveaza_pdf(self)
        except Exception:
            logging.getLogger(__name__).exception('PDF factura %s', self.pk)


class LinieFactura(models.Model):
    UM = [('H87', 'buc'), ('KGM', 'kg'), ('LTR', 'l'), ('MTR', 'm'), ('MTK', 'mp'),
          ('HUR', 'oră'), ('DAY', 'zi'), ('MON', 'lună'), ('XPP', 'set/pachet')]
    COTE = [(Decimal('21'), '21%'), (Decimal('11'), '11%'), (Decimal('9'), '9%'),
            (Decimal('5'), '5%'), (Decimal('0'), '0%')]

    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='linii')
    denumire = models.CharField(max_length=255)
    um = models.CharField('U.M.', max_length=3, choices=UM, default='H87')
    cantitate = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    pret_unitar = models.DecimalField('Preț unitar (fără TVA)', max_digits=14, decimal_places=4)
    cota_tva = models.DecimalField('TVA', max_digits=4, decimal_places=0, choices=COTE,
                                   default=Decimal('21'))

    @property
    def valoare_neta(self) -> Decimal:
        return r2(self.cantitate * self.pret_unitar)

    @property
    def valoare_tva(self) -> Decimal:
        return r2(self.valoare_neta * self.cota_tva / 100)

    def __str__(self):
        return self.denumire
