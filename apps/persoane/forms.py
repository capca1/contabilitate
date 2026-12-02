from decimal import Decimal

from django import forms

from .models import CATEGORII_CHOICES, ObligatiePersoana, Persoana


class PersoanaForm(forms.ModelForm):
    class Meta:
        model = Persoana
        fields = ('nume', 'cnp', 'alias', 'iban', 'activ')
        widgets = {'alias': forms.Textarea(attrs={'rows': 3}), 'iban': forms.Textarea(attrs={'rows': 2})}


class MiscareForm(forms.Form):
    """Mișcare manuală simplă pe o categorie permisă de rolurile persoanei."""
    SENS = [('+', 'Crește datoria firmei către persoană (+)'), ('-', 'Scade datoria firmei / persoana datorează (−)')]
    data = forms.DateField(label='Data', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    categorie = forms.ChoiceField(choices=CATEGORII_CHOICES, label='Categorie')
    sens = forms.ChoiceField(choices=SENS, label='Efect pe sold')
    suma = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0.01'), label='Sumă')
    descriere = forms.CharField(
        max_length=255,
        required=False,
        label='Descriere',
        help_text='Ex. „Avans trezorerie numerar”, „Restituire avans casierie”.',
    )


class ObligatieForm(forms.Form):
    """Înregistrare document sursă (stat salariu, indemnizație mandat, dividende, dobândă, decont)."""
    tip = forms.ChoiceField(choices=ObligatiePersoana.TIPURI)
    data = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    suma_bruta = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0.01'))
    luna_referinta = forms.CharField(max_length=30, required=False)
    nr_document = forms.CharField(max_length=60, required=False)
    descriere = forms.CharField(max_length=255, required=False)

    cas = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0'), required=False)
    cass = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0'), required=False)
    impozit = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0'), required=False)
    cam = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0'), required=False)
    cota_impozit = forms.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal('0'), required=False)
    avans_retinut = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal('0'), required=False)
    mod_decont = forms.ChoiceField(choices=ObligatiePersoana.TIP_DECONT_MOD, required=False)
