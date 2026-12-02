from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone

from apps.facturare.models import Client

from .models import ActAditional, Contract, LinieContract


class ContractForm(forms.ModelForm):
    data_incheiere = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )
    data_inceput = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )
    data_sfarsit = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )
    urmatoarea_facturare = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )

    class Meta:
        model = Contract
        fields = (
            'directie',
            'numar',
            'data_incheiere',
            'data_inceput',
            'data_sfarsit',
            'prelungire_automata',
            'zile_preaviz',
            'stare',
            'client',
            'partener_nume',
            'partener_cif',
            'obiect',
            'valoare',
            'moneda',
            'periodicitate',
            'zi_facturare',
            'termen_plata_zile',
            'urmatoarea_facturare',
            'observatii',
        )

    def __init__(self, *args, firma, **kwargs):
        super().__init__(*args, **kwargs)
        self.firma = firma
        self.fields['client'].queryset = Client.objects.filter(firma=firma)

    def clean_zi_facturare(self):
        z = self.cleaned_data.get('zi_facturare') or 1
        return max(1, min(31, z))

    def clean(self):
        d = super().clean()
        if d.get('directie') == 'client' and not d.get('client') and not d.get('partener_nume'):
            self.add_error('client', 'Alege un client sau completează denumirea partenerului.')
        if d.get('directie') == 'furnizor' and not d.get('partener_nume') and not d.get('client'):
            self.add_error('partener_nume', 'Completează denumirea furnizorului.')
        if d.get('data_sfarsit') and d.get('data_inceput') and d['data_sfarsit'] < d['data_inceput']:
            self.add_error('data_sfarsit', 'Data expirării nu poate fi înaintea datei de început.')
        return d


LinieContractFormSet = inlineformset_factory(
    Contract,
    LinieContract,
    fields=('denumire', 'um', 'cantitate', 'pret_unitar', 'cota_tva'),
    extra=0,
    can_delete=True,
)


class ActAditionalForm(forms.ModelForm):
    data = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )

    class Meta:
        model = ActAditional
        fields = ('numar', 'data', 'descriere')
