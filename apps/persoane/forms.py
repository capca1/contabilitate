from django import forms

from .models import CATEGORII_CHOICES, MiscareSold, Persoana


class PersoanaForm(forms.ModelForm):
    class Meta:
        model = Persoana
        fields = ('nume', 'roluri', 'alias', 'iban', 'activ')
        widgets = {'alias': forms.Textarea(attrs={'rows': 3}), 'iban': forms.Textarea(attrs={'rows': 2})}


class MiscareForm(forms.Form):
    """Mișcare manuală (salariu net datorat, decont de cheltuieli, dividende datorate etc.)."""
    SENS = [('+', 'Crește datoria firmei către persoană (+)'), ('-', 'Scade datoria firmei / persoana datorează (−)')]
    data = forms.DateField(label='Data', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    categorie = forms.ChoiceField(choices=CATEGORII_CHOICES, label='Categorie')
    sens = forms.ChoiceField(choices=SENS, label='Efect pe sold')
    suma = forms.DecimalField(max_digits=16, decimal_places=2, min_value=0.01, label='Sumă')
    descriere = forms.CharField(max_length=255, required=False, label='Descriere',
                                help_text='Ex. „Salariu net septembrie 2026", „Decont cheltuieli — bon carburant".')
