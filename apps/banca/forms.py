from django import forms

from .models import ContBancar


class ContForm(forms.ModelForm):
    class Meta:
        model = ContBancar
        fields = ('banca', 'iban', 'moneda', 'denumire', 'activ')

    def clean_iban(self):
        iban = ''.join(self.cleaned_data['iban'].split()).upper()
        if len(iban) < 15 or not iban[:2].isalpha():
            raise forms.ValidationError('IBAN invalid.')
        return iban


class RegulaForm(forms.ModelForm):
    class Meta:
        from .models import RegulaBanca as _R
        model = _R
        fields = ('camp', 'contine', 'actiune', 'nota')
