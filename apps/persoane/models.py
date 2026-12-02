"""Decontări cu persoane structurate pe roluri (salariat / administrator / asociat) și conturi contabile.

Convenție de semn pentru `MiscareSold.suma`:
**pozitiv = crește datoria firmei către persoană / scade creanța firmei asupra persoanei**;
**negativ = scade datoria firmei / crește suma pe care persoana o datorează (sau trebuie să o justifice)**.
O tranzacție bancară încasată de la persoană (bani intrați în firmă) are semn +, o plată către persoană are semn −
(exact semnul tranzacției).
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.firme.models import Firma

ROLURI = [
    ('salariat', 'Salariat (CIM)'),
    ('administrator', 'Administrator (Mandat)'),
    ('asociat', 'Asociat / Acționar'),
]
ROLURI_DICT = dict(ROLURI)

# Fiecare categorie corespunde unui cont contabil precis și este permisă doar rolurilor compatibile.
CATEGORII_META = [
    {
        'cod': 'salariu',
        'eticheta': 'Salarii datorate',
        'cont': '421',
        'cont_titlu': '421 — Personal, salarii datorate',
        'rol': 'salariat',
        'roluri': frozenset({'salariat'}),
        'natura': 'pasiv',
        'descriere': 'Drepturi salariale nete din statul de plată (CIM) și plata acestora.',
    },
    {
        'cod': 'avans_salariu',
        'eticheta': 'Avansuri salariu (chenzina I)',
        'cont': '425',
        'cont_titlu': '425 — Avansuri acordate personalului',
        'rol': 'salariat',
        'roluri': frozenset({'salariat'}),
        'natura': 'activ',
        'descriere': 'Avansuri din salariu plătite în cursul lunii; se regularizează pe statul de plată.',
    },
    {
        'cod': 'indemnizatie_mandat',
        'eticheta': 'Indemnizație mandat administrator',
        'cont': '421.MANDAT',
        'cont_titlu': '421.MANDAT — Remunerații mandat administrator',
        'rol': 'administrator',
        'roluri': frozenset({'administrator'}),
        'natura': 'pasiv',
        'descriere': 'Indemnizația netă din contractul de mandat (venit asimilat salariilor) și plata ei.',
    },
    {
        'cod': 'avans_decontare',
        'eticheta': 'Avansuri spre decontare',
        'cont': '542',
        'cont_titlu': '542 — Avansuri de trezorerie',
        'rol': 'salariat',
        'roluri': frozenset({'salariat', 'administrator'}),
        'natura': 'activ',
        'descriere': 'Sume acordate pentru cheltuieli/diurnă; se justifică prin decont sau se restituie.',
    },
    {
        'cod': 'imprumut_asociat',
        'eticheta': 'Împrumuturi asociat (creditare)',
        'cont': '4551',
        'cont_titlu': '4551 — Asociați, conturi curente',
        'rol': 'asociat',
        'roluri': frozenset({'asociat'}),
        'natura': 'pasiv',
        'descriere': 'Bani aduși de asociat în firmă (creditare) și rambursările acestora.',
    },
    {
        'cod': 'dobanda_asociat',
        'eticheta': 'Dobânzi împrumut asociat',
        'cont': '4558',
        'cont_titlu': '4558 — Asociați, dobânzi la conturi curente',
        'rol': 'asociat',
        'roluri': frozenset({'asociat'}),
        'natura': 'pasiv',
        'descriere': 'Dobânda netă aferentă împrumutului de la asociat și plata acesteia.',
    },
    {
        'cod': 'dividende',
        'eticheta': 'Dividende de plată',
        'cont': '457',
        'cont_titlu': '457 — Dividende de plată',
        'rol': 'asociat',
        'roluri': frozenset({'asociat'}),
        'natura': 'pasiv',
        'descriere': 'Dividende nete repartizate prin hotărâre AGA și plățile către asociat.',
    },
    {
        'cod': 'capital_social',
        'eticheta': 'Decontări privind capitalul',
        'cont': '456',
        'cont_titlu': '456 — Decontări cu acționarii/asociații privind capitalul',
        'rol': 'asociat',
        'roluri': frozenset({'asociat'}),
        'natura': 'pasiv',
        'descriere': 'Aporturi la capitalul social sau restituiri de capital.',
    },
    {
        'cod': 'cheltuieli_personal',
        'eticheta': 'Cheltuieli din fonduri proprii',
        'cont': '462',
        'cont_titlu': '462 — Creditori diverși (cheltuieli decontate)',
        'rol': 'general',
        'roluri': frozenset({'salariat', 'administrator', 'asociat'}),
        'natura': 'pasiv',
        'descriere': 'Cheltuieli ale firmei plătite din bani personali și rambursarea lor.',
    },
    {
        'cod': 'alte',
        'eticheta': 'Alte decontări',
        'cont': '461/462',
        'cont_titlu': '461 / 462 — Debitori / Creditori diverși',
        'rol': 'general',
        'roluri': frozenset({'salariat', 'administrator', 'asociat'}),
        'natura': 'mixt',
        'descriere': 'Alte decontări cu persoana care nu se încadrează mai sus.',
    },
]

CATEGORII_BY_CODE = {c['cod']: c for c in CATEGORII_META}
CATEGORII = [(c['cod'], c['eticheta'], c['cont_titlu'], c['descriere']) for c in CATEGORII_META]
CATEGORII_CHOICES = [(c['cod'], c['eticheta']) for c in CATEGORII_META]


class Persoana(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='persoane')
    nume = models.CharField(max_length=150)
    cnp = models.CharField('CNP / NIF', max_length=20, blank=True,
                           help_text='Opțional — util pentru state de salarii, D112, D205 și contracte.')
    roluri = models.CharField(max_length=100, blank=True,
                              help_text='Sumar text al rolurilor active (sincronizat automat).')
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

    def roluri_active(self) -> list[str]:
        """Lista codurilor de roluri active din `RolPersoana`, în ordinea standard."""
        active = {r.rol for r in self.roluri_definite.all() if r.activ}
        return [cod for cod, _ in ROLURI if cod in active]

    def roluri_display(self) -> str:
        active = self.roluri_active()
        if active:
            return ', '.join(ROLURI_DICT[r] for r in active if r in ROLURI_DICT)
        return self.roluri

    def sincronizeaza_roluri_text(self, save: bool = True) -> None:
        text = ', '.join(
            ROLURI_DICT[r].split(' (')[0].lower()
            for r in self.roluri_active()
            if r in ROLURI_DICT
        )
        if text != self.roluri:
            self.roluri = text[:100]
            if save and self.pk:
                self.save(update_fields=['roluri'])

    def categorii_permise(self) -> list[dict]:
        """Categoriile contabile permise de rolurile active; fără roluri configurate -> toate (compatibilitate)."""
        active = set(self.roluri_active())
        if not active:
            return list(CATEGORII_META)
        return [c for c in CATEGORII_META if c['roluri'] & active]

    def permite_categorie(self, cod: str) -> bool:
        meta = CATEGORII_BY_CODE.get(cod)
        if not meta:
            return False
        active = set(self.roluri_active())
        if not active:
            return True
        return bool(meta['roluri'] & active)


class RolPersoana(models.Model):
    """Rol explicit al unei persoane în firmă, cu parametrii contractuali/fiscali proprii."""
    persoana = models.ForeignKey(Persoana, on_delete=models.CASCADE, related_name='roluri_definite')
    rol = models.CharField(max_length=20, choices=ROLURI)
    activ = models.BooleanField(default=True)
    data_inceput = models.DateField('Dată început', null=True, blank=True)
    data_sfarsit = models.DateField('Dată sfârșit', null=True, blank=True)

    # Salariat (CIM) / Administrator (Mandat)
    nr_contract = models.CharField('Nr. contract / mandat', max_length=60, blank=True)
    functie = models.CharField('Funcție / calitate', max_length=120, blank=True)
    remuneratie_bruta = models.DecimalField(
        'Remunerație brută lunară', max_digits=12, decimal_places=2, null=True, blank=True
    )
    functie_de_baza = models.BooleanField('Funcție de bază', default=True)

    # Asociat / Acționar
    procent_participare = models.DecimalField(
        'Participare (%)', max_digits=5, decimal_places=2, null=True, blank=True
    )
    capital_subscris = models.DecimalField(
        'Capital subscris', max_digits=14, decimal_places=2, null=True, blank=True
    )
    observatii = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = [('persoana', 'rol')]
        ordering = ['id']
        verbose_name = 'Rol persoană'
        verbose_name_plural = 'Roluri persoană'

    def __str__(self):
        return f'{self.persoana} — {self.get_rol_display()}'


class ObligatiePersoana(models.Model):
    """Document contabil sursă pe rol (stat salariu, indemnizație mandat, hotărâre dividende, dobândă, decont).

    Generează automat mișcarea/mișcările în `MiscareSold` și păstrează liniile duble (Debit / Credit)
    pentru integrarea cu modulul Contabilitate.
    """
    TIPURI = [
        ('stat_salariu', 'Stat salariu (CIM)'),
        ('stat_mandat', 'Indemnizație mandat administrator'),
        ('dividende', 'Hotărâre AGA — Dividende'),
        ('dobanda_imprumut', 'Dobândă împrumut asociat'),
        ('decont_cheltuieli', 'Decont cheltuieli / justificare avans'),
    ]
    TIP_ROL = {
        'stat_salariu': 'salariat',
        'stat_mandat': 'administrator',
        'dividende': 'asociat',
        'dobanda_imprumut': 'asociat',
        'decont_cheltuieli': 'general',
    }
    TIP_DECONT_MOD = [
        ('justifica_avans', 'Justifică avans spre decontare (542)'),
        ('fonduri_proprii', 'Plătit din fonduri proprii (462)'),
    ]

    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='obligatii_persoane')
    persoana = models.ForeignKey(Persoana, on_delete=models.CASCADE, related_name='obligatii')
    tip = models.CharField(max_length=25, choices=TIPURI)
    rol = models.CharField(max_length=20, blank=True)
    data = models.DateField(db_index=True)
    luna_referinta = models.CharField('Perioadă / Referință', max_length=30, blank=True,
                                      help_text='Ex. 2026-11 sau An 2025.')
    nr_document = models.CharField('Nr. document / hotărâre', max_length=60, blank=True)
    descriere = models.CharField(max_length=255, blank=True)

    suma_bruta = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0'))
    cas = models.DecimalField('CAS (25%)', max_digits=16, decimal_places=2, default=Decimal('0'))
    cass = models.DecimalField('CASS (10%)', max_digits=16, decimal_places=2, default=Decimal('0'))
    impozit = models.DecimalField('Impozit reținut', max_digits=16, decimal_places=2, default=Decimal('0'))
    cam = models.DecimalField('CAM (2,25%)', max_digits=16, decimal_places=2, default=Decimal('0'))
    avans_retinut = models.DecimalField('Avans salariu reținut (425)', max_digits=16, decimal_places=2,
                                        default=Decimal('0'))
    suma_neta = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal('0'))

    linii_contabile = models.JSONField(default=list, blank=True)
    creat_de = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name='+')
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data', '-id']
        verbose_name = 'Obligație persoană'
        verbose_name_plural = 'Obligații persoane'

    def __str__(self):
        return f'{self.persoana} · {self.get_tip_display()} ({self.data:%d.%m.%Y}) — {self.suma_neta}'


class MiscareSold(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name='miscari_sold')
    persoana = models.ForeignKey(Persoana, on_delete=models.CASCADE, related_name='miscari')
    data = models.DateField(db_index=True)
    rol = models.CharField(max_length=20, blank=True)
    categorie = models.CharField(max_length=25, choices=CATEGORII_CHOICES)
    suma = models.DecimalField(max_digits=16, decimal_places=2,
                               help_text='Pozitiv = firma datorează persoanei; negativ = persoana datorează firmei.')
    descriere = models.CharField(max_length=255, blank=True)
    obligatie = models.ForeignKey(ObligatiePersoana, null=True, blank=True, on_delete=models.CASCADE,
                                  related_name='miscari')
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

    @property
    def cont_contabil(self) -> str:
        return (CATEGORII_BY_CODE.get(self.categorie) or {}).get('cont', '461/462')

    @property
    def rol_efectiv(self) -> str:
        return self.rol or (CATEGORII_BY_CODE.get(self.categorie) or {}).get('rol', 'general')

    def nota_contabila_implicita(self, cont_trezorerie: str = '5121') -> str:
        """Returnează formula contabilă estimată (Debit = Credit) pentru această mișcare."""
        cont = self.cont_contabil
        if self.obligatie_id and self.obligatie.linii_contabile:
            prima = self.obligatie.linii_contabile[0]
            return f"{prima.get('debit', '')} = {prima.get('credit', '')}"
        if self.tranzactie_id:
            if self.suma < 0:
                return f'{cont} = {cont_trezorerie}'
            return f'{cont_trezorerie} = {cont}'
        if self.categorie == 'avans_decontare' and self.suma > 0:
            return f'6xx/401 = {cont}'
        if self.suma > 0:
            return f'6xx/117 = {cont}'
        return f'{cont} = 5311/6xx'
