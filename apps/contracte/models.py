import datetime as dt
from decimal import Decimal

from django.db import models
from django.utils import timezone

from apps.facturare.models import Client, Factura, LinieFactura, r2
from apps.firme.models import Firma, normalize_cif


class Contract(models.Model):
    DIRECTII = [
        ('client', 'Contract client (vânzări)'),
        ('furnizor', 'Contract furnizor (achiziții)'),
    ]
    STARI = [
        ('activ', 'Activ'),
        ('suspendat', 'Suspendat'),
        ('incheiat', 'Încheiat'),
        ('reziliat', 'Reziliat'),
    ]
    PERIODICITATI = [
        ('unic', 'Fără recurență (la cerere)'),
        ('lunar', 'Lunar'),
        ('trimestrial', 'Trimestrial'),
        ('anual', 'Anual'),
    ]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='contracte')
    directie = models.CharField(max_length=10, choices=DIRECTII, default='client')
    numar = models.CharField('Număr contract', max_length=60)
    data_incheiere = models.DateField('Data încheierii', default=timezone.localdate)
    data_inceput = models.DateField('Data începerii', null=True, blank=True)
    data_sfarsit = models.DateField('Data expirării', null=True, blank=True)
    prelungire_automata = models.BooleanField('Prelungire automată', default=False)
    zile_preaviz = models.PositiveIntegerField('Zile avertizare expirare', default=30)
    stare = models.CharField(max_length=12, choices=STARI, default='activ', db_index=True)

    client = models.ForeignKey(
        Client,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='contracte',
    )
    partener_nume = models.CharField('Partener', max_length=255, blank=True)
    partener_cif = models.CharField('CUI partener', max_length=20, blank=True)

    obiect = models.CharField('Obiectul contractului', max_length=255)
    valoare = models.DecimalField('Valoare estimată / periodică', max_digits=14, decimal_places=2, null=True, blank=True)
    moneda = models.CharField(max_length=3, choices=Factura.MONEDE, default='RON')

    periodicitate = models.CharField(max_length=12, choices=PERIODICITATI, default='unic')
    zi_facturare = models.PositiveSmallIntegerField('Ziua emiterii', default=1)
    termen_plata_zile = models.PositiveSmallIntegerField('Termen plată (zile)', default=15)
    ultima_facturare = models.DateField(null=True, blank=True)
    urmatoarea_facturare = models.DateField(null=True, blank=True, db_index=True)

    observatii = models.TextField(blank=True)
    fisier = models.FileField(upload_to='contracte/%Y/%m/', blank=True)
    nume_fisier = models.CharField(max_length=255, blank=True)

    creat_la = models.DateTimeField(auto_now_add=True)
    actualizat_la = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_incheiere', '-id']
        verbose_name = 'Contract'
        verbose_name_plural = 'Contracte'

    def save(self, *args, **kwargs):
        if self.client_id:
            self.partener_nume = self.client.denumire
            self.partener_cif = self.client.cif
        elif self.partener_cif:
            norm = normalize_cif(self.partener_cif)
            if norm:
                self.partener_cif = norm
        super().save(*args, **kwargs)

    @property
    def partener_afisat(self) -> str:
        return self.client.denumire if self.client_id else self.partener_nume

    @property
    def cif_afisat(self) -> str:
        return self.client.cif_tva if self.client_id else self.partener_cif

    @property
    def zile_pana_la_expirare(self):
        if not self.data_sfarsit or self.stare != 'activ':
            return None
        return (self.data_sfarsit - dt.date.today()).days

    @property
    def expira_curand(self) -> bool:
        z = self.zile_pana_la_expirare
        return z is not None and z <= self.zile_preaviz

    @property
    def scadent_facturare(self) -> bool:
        return (
            self.directie == 'client'
            and self.stare == 'activ'
            and self.periodicitate != 'unic'
            and self.urmatoarea_facturare is not None
            and self.urmatoarea_facturare <= dt.date.today()
        )

    def calculeaza_total_linii(self) -> dict[str, Decimal]:
        baza = Decimal('0')
        tva = Decimal('0')
        for l in self.linii.all():
            baza += l.valoare_neta
            tva += l.valoare_tva
        return {'fara_tva': baza, 'tva': tva, 'total': baza + tva}

    def __str__(self):
        return f'{self.numar} — {self.partener_afisat}'


class LinieContract(models.Model):
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='linii')
    denumire = models.CharField(max_length=255)
    um = models.CharField('U.M.', max_length=3, choices=LinieFactura.UM, default='MON')
    cantitate = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    pret_unitar = models.DecimalField('Preț unitar (fără TVA)', max_digits=14, decimal_places=4)
    cota_tva = models.DecimalField('TVA', max_digits=4, decimal_places=0, choices=LinieFactura.COTE, default=Decimal('21'))

    class Meta:
        ordering = ['id']

    @property
    def valoare_neta(self) -> Decimal:
        return r2(self.cantitate * self.pret_unitar)

    @property
    def valoare_tva(self) -> Decimal:
        return r2(self.valoare_neta * self.cota_tva / 100)

    def __str__(self):
        return self.denumire


class ActAditional(models.Model):
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='acte_aditionale')
    numar = models.CharField('Număr act', max_length=60)
    data = models.DateField(default=timezone.localdate)
    descriere = models.CharField(max_length=255, blank=True)
    fisier = models.FileField(upload_to='contracte/acte/%Y/%m/', blank=True)
    nume_fisier = models.CharField(max_length=255, blank=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data', '-id']
        verbose_name = 'Act adițional'
        verbose_name_plural = 'Acte adiționale'

    def __str__(self):
        return f'Act {self.numar} ({self.contract.numar})'
