"""Decontări cu persoane (administrator / asociat / salariat): solduri separate pe categorii.

Convenție de semn pentru `MiscareSold.suma`: **pozitiv = firma datorează persoanei**, **negativ = persoana datorează firmei**.
O tranzacție bancară încasată de la persoană (bani intrați în firmă) are semn +, o plată către persoană are semn −
(exact semnul tranzacției). Soldul fiecărei categorii este suma mișcărilor ei.
"""
from django.conf import settings
from django.db import models

from apps.firme.models import Firma


class Persoana(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='persoane')
    nume = models.CharField(max_length=150)
    roluri = models.CharField(max_length=100, blank=True, help_text='Ex. administrator, asociat, salariat.')
    alias = models.TextField('Variante de nume din extrase', blank=True,
                             help_text='Câte una pe linie, așa cum apar în extrase (ex. „Dan Andrei C").')
    iban = models.TextField('IBAN-uri personale', blank=True, help_text='Câte unul pe linie; ajută la recunoaștere.')
    activ = models.BooleanField(default=True)

    class Meta:
        ordering = ['nume']
        verbose_name = 'Persoană'
        verbose_name_plural = 'Persoane'

    def __str__(self):
        return self.nume

    def nume_potrivire(self) -> list[str]:
        return [x.strip() for x in [self.nume, *self.alias.splitlines()] if x.strip()]

    def ibanuri(self) -> set[str]:
        return {''.join(x.split()).upper() for x in self.iban.splitlines() if x.strip()}


CATEGORII = [
    ('salariu', 'Salariu net', '421 — personal, remunerații datorate',
     'Drepturi de salariu net (statul de plată) și plățile lor.'),
    ('avans_decontare', 'Avansuri spre decontare', '542 — avansuri de trezorerie',
     'Sume date persoanei ca avans; se justifică prin deconturi/cheltuieli sau se restituie.'),
    ('imprumut_asociat', 'Împrumuturi de la asociat', '455 — asociați, conturi curente',
     'Bani aduși de asociat în firmă și rambursările lor.'),
    ('cheltuieli_personal', 'Cheltuieli plătite din fonduri proprii', '462 — creditori diverși',
     'Cheltuieli ale firmei plătite de persoană din banii ei și rambursarea lor.'),
    ('dividende', 'Dividende', '457 — asociați, dividende de plată', 'Dividende datorate asociatului și plata lor.'),
    ('alte', 'Alte decontări', '461/462', 'Orice altă decontare cu persoana.'),
]
CATEGORII_CHOICES = [(k, e) for k, e, _, _ in CATEGORII]


class MiscareSold(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='miscari_sold')
    persoana = models.ForeignKey(Persoana, on_delete=models.CASCADE, related_name='miscari')
    data = models.DateField(db_index=True)
    categorie = models.CharField(max_length=20, choices=CATEGORII_CHOICES)
    suma = models.DecimalField(max_digits=16, decimal_places=2,
                               help_text='Pozitiv = firma datorează persoanei; negativ = persoana datorează firmei.')
    descriere = models.CharField(max_length=255, blank=True)
    tranzactie = models.ForeignKey('banca.TranzactieBancara', null=True, blank=True, on_delete=models.CASCADE,
                                   related_name='miscari_sold')
    document_contabil = models.ForeignKey('dosar.DocumentContabil', null=True, blank=True, on_delete=models.SET_NULL,
                                          related_name='+')
    document_spv = models.ForeignKey('efactura.DocumentSPV', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    creat_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['data', 'id']
        verbose_name = 'Mișcare în sold'
        verbose_name_plural = 'Mișcări în sold'

    def __str__(self):
        return f'{self.persoana} {self.data:%d.%m.%Y} {self.get_categorie_display()} {self.suma}'
