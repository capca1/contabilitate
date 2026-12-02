"""Contabilitate generală (OMFP 1802/2014): Plan de conturi comun + analitice pe firmă, solduri inițiale, note, închidere și balanță."""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.firme.models import Firma


class ContContabil(models.Model):
    CLASE = [
        (1, 'Clasa 1 — Conturi de capitaluri, provizioane și împrumuturi'),
        (2, 'Clasa 2 — Conturi de imobilizări'),
        (3, 'Clasa 3 — Conturi de stocuri și producție în curs'),
        (4, 'Clasa 4 — Conturi de terți'),
        (5, 'Clasa 5 — Conturi de trezorerie'),
        (6, 'Clasa 6 — Conturi de cheltuieli'),
        (7, 'Clasa 7 — Conturi de venituri'),
    ]
    TIPURI = [
        ('A', 'Activ'),
        ('P', 'Pasiv'),
        ('B', 'Bifuncțional'),
    ]

    # firma = NULL -> cont sintetic comun tuturor firmelor; firma != NULL -> analitic propriu acelei firme.
    firma = models.ForeignKey(
        Firma,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='conturi_analitice',
    )
    cod = models.CharField('Simbol cont', max_length=24, db_index=True)
    denumire = models.CharField('Denumire cont', max_length=255)
    clasa = models.PositiveSmallIntegerField(choices=CLASE, db_index=True)
    tip = models.CharField(max_length=1, choices=TIPURI, default='B')
    parinte = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='analitice',
    )
    este_sistem = models.BooleanField(
        default=False,
        help_text='Cont standard OMFP din planul general comun; nu se șterge.',
    )
    activ = models.BooleanField(default=True)

    class Meta:
        ordering = ['cod', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['cod'],
                condition=Q(firma__isnull=True),
                name='uniq_cont_global_cod',
            ),
            models.UniqueConstraint(
                fields=['firma', 'cod'],
                condition=Q(firma__isnull=False),
                name='uniq_cont_firma_cod',
            ),
        ]
        verbose_name = 'Cont contabil'
        verbose_name_plural = 'Plan de conturi'

    def save(self, *args, **kwargs):
        self.cod = (self.cod or '').strip().upper()
        if not self.clasa and self.cod and self.cod[0].isdigit():
            c = int(self.cod[0])
            if 1 <= c <= 7:
                self.clasa = c
        super().save(*args, **kwargs)

    @classmethod
    def pentru_firma(cls, firma):
        return cls.objects.filter(Q(firma__isnull=True) | Q(firma=firma), activ=True).order_by('cod')

    @classmethod
    def rezolva_cod(cls, firma, cod: str):
        """Găsește contul după simbol: mai întâi analiticul firmei, apoi contul comun global."""
        norm = (cod or '').strip().upper()
        if not norm:
            return None
        cont = cls.objects.filter(firma=firma, cod=norm).first()
        if cont:
            return cont
        return cls.objects.filter(firma__isnull=True, cod=norm).first()

    @property
    def este_comun(self) -> bool:
        return self.firma_id is None

    def __str__(self):
        return f'{self.cod} — {self.denumire}'


class SoldInitial(models.Model):
    """Sold de început preluat pentru un cont al firmei la o dată de referință (ex. 1 ianuarie)."""
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='solduri_initiale')
    data = models.DateField(db_index=True)
    cont = models.ForeignKey(ContContabil, on_delete=models.PROTECT, related_name='solduri_initiale')
    debit = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0.00'))
    credit = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0.00'))
    observatii = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['cont__cod']
        constraints = [
            models.UniqueConstraint(fields=['firma', 'data', 'cont'], name='uniq_sold_initial_firma_data_cont')
        ]
        verbose_name = 'Sold inițial'
        verbose_name_plural = 'Solduri inițiale'

    def __str__(self):
        return f'{self.firma.cif} {self.data} {self.cont.cod}: D={self.debit} C={self.credit}'


class NotaContabila(models.Model):
    TIPURI = [
        ('manual', 'Notă manuală'),
        ('factura_emisa', 'Factură emisă'),
        ('banca', 'Extras bancar'),
        ('persoana', 'Decontare / obligație persoană'),
        ('document', 'Document extern / e-Factura primită'),
        ('inchidere_tva', 'Regularizare TVA'),
        ('inchidere_rezultat', 'Închidere venituri / cheltuieli (121)'),
        ('fiscal', 'Impozit micro / profit'),
    ]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='note_contabile')
    numar = models.PositiveIntegerField()
    data = models.DateField(db_index=True)
    tip = models.CharField(max_length=25, choices=TIPURI, default='manual', db_index=True)
    nr_document = models.CharField('Nr. document', max_length=80, blank=True)
    explicatie = models.CharField(max_length=255)
    sursa_tip = models.CharField(max_length=40, blank=True, db_index=True)
    sursa_id = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    creat_de = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['data', 'numar', 'id']
        verbose_name = 'Notă contabilă'
        verbose_name_plural = 'Note contabile'

    @classmethod
    def urmatorul_numar(cls, firma, an: int) -> int:
        ultimul = cls.objects.filter(firma=firma, data__year=an).order_by('-numar').values_list('numar', flat=True).first()
        return (ultimul or 0) + 1

    @property
    def total_suma(self) -> Decimal:
        return sum((l.suma for l in self.linii.all()), Decimal('0.00'))

    def __str__(self):
        return f'NC {self.numar} / {self.data:%d.%m.%Y} — {self.explicatie}'


class LinieNotaContabila(models.Model):
    """Articol contabil elementar (Cont Debit = Cont Credit = Sumă), garantează D=C pe fiecare notă."""
    nota = models.ForeignKey(NotaContabila, on_delete=models.CASCADE, related_name='linii')
    ordine = models.PositiveSmallIntegerField(default=0)
    cont_debit = models.ForeignKey(ContContabil, on_delete=models.PROTECT, related_name='linii_debit')
    cont_credit = models.ForeignKey(ContContabil, on_delete=models.PROTECT, related_name='linii_credit')
    suma = models.DecimalField(max_digits=16, decimal_places=2)
    explicatie = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['ordine', 'id']
        verbose_name = 'Linie notă contabilă'
        verbose_name_plural = 'Linii note contabile'


class PerioadaContabila(models.Model):
    """Starea lunii contabile (deschisă / închisă) + legătura cu notele de închidere."""
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='perioade_contabile')
    an = models.PositiveSmallIntegerField()
    luna = models.PositiveSmallIntegerField()
    inchisa = models.BooleanField(default=False)
    inchisa_la = models.DateTimeField(null=True, blank=True)
    inchisa_de = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    nota_tva = models.ForeignKey(
        NotaContabila, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )
    nota_rezultat = models.ForeignKey(
        NotaContabila, null=True, blank=True, on_delete=models.SET_NULL, related_name='+'
    )

    class Meta:
        ordering = ['-an', '-luna']
        constraints = [
            models.UniqueConstraint(fields=['firma', 'an', 'luna'], name='uniq_perioada_firma_an_luna')
        ]
        verbose_name = 'Perioadă contabilă'
        verbose_name_plural = 'Perioade contabile'

    def __str__(self):
        return f'{self.firma.cif} {self.an}-{self.luna:02d} ({"Închisă" if self.inchisa else "Deschisă"})'
